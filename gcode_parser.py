import re
import json
from pathlib import Path
from datetime import datetime


class GCodeInspector:
    """
    Analisador de ficheiros G-Code exportados pelo Orca Slicer / Bambu Studio
    para a impressora Bambu Lab A1 Combo (GGMaker 3D).
    Extrai:
      - Tempo estimado de impressão
      - Consumo de filamento em gramas e metros (total e por slot AMS Lite)
      - Temperaturas máximas de bico e mesa aquecida
      - Número de camadas e trocas de filamento
      - Acumulador de horas de manutenção preventiva da Bambu Lab A1
    """

    MAINTENANCE_INTERVALS = {
        "eixo_x_lubrificacao": {"nome": "Lubrificação do Trilho Linear Eixo X", "intervalo_h": 50.0},
        "eixos_yz_lubrificacao": {"nome": "Lubrificação dos Eixos Y e Fusos Z", "intervalo_h": 150.0},
        "limpeza_extrusora_bico": {"nome": "Limpeza da Extrusora e Bico (Cold Pull)", "intervalo_h": 250.0},
        "verificacao_correias_ams": {"nome": "Tensão de Correias e Tubos PTFE AMS Lite", "intervalo_h": 400.0},
    }

    def __init__(self, data_dir="data"):
        self.data_dir = Path(data_dir)
        self.data_dir.mkdir(parents=True, exist_ok=True)
        self.state_file = self.data_dir / "manutencao_a1.json"
        self._ensure_state()

    def _ensure_state(self):
        if not self.state_file.exists():
            initial = {
                "impressora": "Bambu Lab A1 Combo",
                "horas_totais": 42.5,
                "ultimo_reset": {k: 0.0 for k in self.MAINTENANCE_INTERVALS},
                "historico": []
            }
            self._save_state(initial)

    def _load_state(self):
        with open(self.state_file, "r", encoding="utf-8") as f:
            return json.load(f)

    def _save_state(self, state):
        with open(self.state_file, "w", encoding="utf-8") as f:
            json.dump(state, f, indent=2, ensure_ascii=False)

    @staticmethod
    def _parse_time_to_hours(time_str):
        total_seconds = 0
        for val, unit in re.findall(r"(\d+)\s*([dhms])", time_str.lower()):
            v = int(val)
            if unit == "d":
                total_seconds += v * 86400
            elif unit == "h":
                total_seconds += v * 3600
            elif unit == "m":
                total_seconds += v * 60
            elif unit == "s":
                total_seconds += v
        return round(total_seconds / 3600.0, 3)

    def parse_gcode_text(self, content, filename="arquivo.gcode"):
        time_match = re.search(r";\s*estimated printing time(?: \(normal mode\))?\s*=\s*(.+)", content, re.I)
        time_raw = time_match.group(1).strip() if time_match else "0m"
        horas_estimadas = self._parse_time_to_hours(time_raw)

        grams_match = re.search(r";\s*filament used \[g\]\s*=\s*(.+)", content, re.I)
        slots_g = []
        if grams_match:
            for item in grams_match.group(1).split(","):
                try:
                    val = float(item.strip())
                    if val > 0:
                        slots_g.append(round(val, 2))
                except ValueError:
                    pass
        total_gramas = round(sum(slots_g), 2)

        mm_match = re.search(r";\s*filament used \[mm\]\s*=\s*(.+)", content, re.I)
        total_metros = 0.0
        if mm_match:
            vals_mm = []
            for item in mm_match.group(1).split(","):
                try:
                    vals_mm.append(float(item.strip()))
                except ValueError:
                    pass
            total_metros = round(sum(vals_mm) / 1000.0, 2)

        type_match = re.search(r";\s*filament_type\s*=\s*(.+)", content, re.I)
        materiais = [m.strip() for m in type_match.group(1).split(";")] if type_match else ["PLA"]
        materiais = [m for m in materiais if m]

        nozzle_temps = [int(t) for t in re.findall(r"M10[49]\s+S(\d+)", content) if int(t) > 0]
        bed_temps = [int(t) for t in re.findall(r"M1[49]0\s+S(\d+)", content) if int(t) > 0]

        layers = re.findall(r";\s*LAYER_CHANGE", content, re.I)
        tool_changes = re.findall(r"^T[0-3]\b", content, re.M)

        return {
            "arquivo": filename,
            "tempo_formatado": time_raw,
            "horas_estimadas": horas_estimadas,
            "peso_total_g": total_gramas,
            "slots_ams_g": slots_g if slots_g else [total_gramas],
            "comprimento_m": total_metros,
            "materiais": list(dict.fromkeys(materiais)),
            "temp_bico_max": max(nozzle_temps) if nozzle_temps else 220,
            "temp_mesa_max": max(bed_temps) if bed_temps else 60,
            "total_camadas": len(layers),
            "trocas_ams": max(0, len(tool_changes) - 1)
        }

    def register_print(self, parsed_data):
        state = self._load_state()
        state["horas_totais"] = round(state["horas_totais"] + parsed_data["horas_estimadas"], 2)
        entry = {
            "data": datetime.now().strftime("%d/%m/%Y %H:%M"),
            "arquivo": parsed_data["arquivo"],
            "horas": parsed_data["horas_estimadas"],
            "gramas": parsed_data["peso_total_g"],
            "materiais": ", ".join(parsed_data["materiais"])
        }
        state["historico"].insert(0, entry)
        state["historico"] = state["historico"][:25]
        self._save_state(state)
        return self.get_dashboard_status()

    def reset_maintenance_item(self, item_key):
        state = self._load_state()
        if item_key in self.MAINTENANCE_INTERVALS:
            state["ultimo_reset"][item_key] = state["horas_totais"]
            self._save_state(state)
        return self.get_dashboard_status()

    def get_dashboard_status(self):
        state = self._load_state()
        horas_totais = state["horas_totais"]
        tarefas = []
        for key, meta in self.MAINTENANCE_INTERVALS.items():
            ultimo = state["ultimo_reset"].get(key, 0.0)
            decorrido = round(max(0.0, horas_totais - ultimo), 1)
            intervalo = meta["intervalo_h"]
            pct = min(100, round((decorrido / intervalo) * 100))
            status = "URGENTE" if pct >= 100 else ("ATENCAO" if pct >= 80 else "OK")
            tarefas.append({
                "key": key,
                "nome": meta["nome"],
                "decorrido_h": decorrido,
                "intervalo_h": intervalo,
                "percentual": pct,
                "status": status
            })
        return {
            "impressora": state["impressora"],
            "horas_totais": horas_totais,
            "tarefas": tarefas,
            "historico": state["historico"]
        }

def estimate_print_cost(self, parsed_data, preco_kg_brl=120.0, kwh_brl=0.95):
    custo_filamento = (parsed_data["peso_total_g"] / 1000.0) * preco_kg_brl
    custo_energia = parsed_data["horas_estimadas"] * 0.12 * kwh_brl
    custo_purga_ams = parsed_data["trocas_ams"] * 0.08
    total = round(custo_filamento + custo_energia + custo_purga_ams, 2)
    return {
        "custo_filamento_brl": round(custo_filamento, 2),
        "custo_energia_brl": round(custo_energia, 2),
        "custo_purga_ams_brl": round(custo_purga_ams, 2),
        "custo_estimado_total_brl": total
    }
