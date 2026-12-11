# GGMaker G-Code Inspector & Manutenção Bambu Lab A1 Combo

Ferramenta em **Python (Flask + Regex)** desenvolvida por **Gerson Aguiar (GG)** para inspecionar ficheiros `.gcode` exportados do **Orca Slicer** e controlar o horímetro de manutenção preventiva da **Bambu Lab A1 Combo** na operação da **GGMaker 3D**.

## Funcionalidades
- **Parser de Metadados do Orca Slicer:** Extrai tempo estimado de impressão, gramas por slot do **AMS Lite**, comprimento em metros, temperaturas máximas de bico/mesa, número de camadas e total de trocas de filamento.
- **Horímetro e Plano Preventivo:** Acumula automaticamente as horas de uso e monitoriza os intervalos de lubrificação do trilho linear X (50h), eixos Y/Z (150h), limpeza do bico/extrusora (250h) e inspeção de correias/PTFE (400h).
- **Persistência Local em JSON:** Salva o histórico de fatiamentos e os resets de manutenção em `data/manutencao_a1.json`.

## Como Executar
1. Instale o Flask:
   ```bash
   pip install -r requirements.txt
   ```
2. Execute a aplicação:
   ```bash
   python app.py
   ```
3. Abra `http://localhost:5001` no navegador.

## Estimativa de Custo Operacional
- O endpoint `POST /api/analyze` calcula automaticamente o custo de filamento, energia elétrica da **Bambu Lab A1** e perdas de purga do **AMS Lite**.

