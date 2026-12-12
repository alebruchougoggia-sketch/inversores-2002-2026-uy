# inversores-2002-2026-uy
# Comparación de 4 Inversores (USD 10.000 desde el 01/04/2002)

Script en Python (`inversores_2002.py`) para comparar cuatro estrategias desde el 1 de abril de 2002 hasta hoy:
1. Plazo fijo en `$` (renovado y valuado en USD).
2. USD en cuenta (0% nominal).
3. Treasury 3 años (`GS3` vía FRED).
4. SPY con dividendos reinvertidos (`Yahoo Finance`).

## Archivos y uso
- `bank_interest_rates.csv`: tasas pasivas en `$` (BCU / export).
- `tipo_cambio.csv`: serie de `USD/UYU` (`fecha,tc`).
- Ejecución: `pip install pandas matplotlib yfinance` y luego `python inversores_2002.py`.

*Nota: sin impuestos, comisiones ni spread cambiario.*
