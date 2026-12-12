"""
Comparación de 4 inversores con USD 10.000 desde el 1 de abril de 2002.
  1) Plazo fijo en pesos (renovado a la tasa pasiva vigente), convertido a USD
  2) USD en cuenta bancaria uruguaya (0% de interés)
  3) USD en Treasuries (serie FRED, ver TREASURY_SERIES)
  4) USD en SPY con dividendos reinvertidos

Archivos necesarios en la misma carpeta (si lo corrés otro día, actualizá la última fila de tipo_cambio.csv):
  - bank_interest_rates.csv  (export de Alphacast/BCU; se usa "Tasas pasivas: $, promedio")
  - tipo_cambio.csv (OPCIONAL, solo si Yahoo no llega hasta 2002): columnas fecha, tc (UYU por USD)
Requiere: pip install pandas matplotlib yfinance
"""
import os
import pandas as pd
import matplotlib.pyplot as plt
import matplotlib.dates as mdates
import yfinance as yf

# ---------------- Configuración ----------------
TASAS_CSV = "bank_interest_rates.csv"
COLUMNA_TASA = "Tasas pasivas: $, promedio"
TC_CSV = "tipo_cambio.csv"
USAR_TC_CSV = True           # True: usa SOLO tipo_cambio.csv (cierres anuales + TC inicial) y no Yahoo
FUENTE_TC = "dineroeneltiempo.com"   # se muestra en la nota al pie
TREASURY_SERIES = "GS3"      # 3-year Treasury (FRED). Alternativa: "TB3MS" (T-bill 3 meses)
RENOVACION_PF = "anual"      # "anual": renueva cada 1/abril a la tasa de ese mes | "mensual": renueva todos los meses
INICIO = pd.Timestamp("2002-04-01")   # Yahoo (UYU=X) tiene datos desde esta fecha
MONTO = 10_000
HOY = pd.Timestamp.today().normalize()
# -----------------------------------------------


def leer_tasas(path, col):
    # Las filas 2 a 10 del archivo son metadatos (Area, Currency, Unit, Id...)
    df = pd.read_csv(path, skiprows=range(1, 10))
    df = df.rename(columns={df.columns[0]: "fecha"})
    df["fecha"] = pd.to_datetime(df["fecha"])
    s = pd.to_numeric(df[col], errors="coerce")
    s.index = df["fecha"]
    return s.dropna().sort_index()


def leer_serie(path, col):
    df = pd.read_csv(path)
    df.columns = ["fecha", col]
    try:                                   # fechas tipo 2002-04-01
        df["fecha"] = pd.to_datetime(df["fecha"], format="ISO8601")
    except (ValueError, TypeError):        # fechas tipo 01/04/2002
        df["fecha"] = pd.to_datetime(df["fecha"], dayfirst=True)
    df[col] = pd.to_numeric(df[col], errors="coerce")
    return df.dropna().set_index("fecha")[col].sort_index()


def cerrar_yahoo(ticker, start):
    s = yf.download(ticker, start=start, auto_adjust=True, progress=False)["Close"]
    s = s.iloc[:, 0] if hasattr(s, "columns") else s
    s = s.dropna()
    s.index = pd.to_datetime(s.index).tz_localize(None)
    return s


def cargar_tc():
    """UYU por USD. Con USAR_TC_CSV usa solo el CSV oficial; si no, Yahoo (UYU=X) completado con el CSV."""
    if USAR_TC_CSV:
        if not os.path.exists(TC_CSV):
            raise SystemExit(f"USAR_TC_CSV = True pero no encuentro {TC_CSV}.")
        return leer_serie(TC_CSV, "tc")

    y = cerrar_yahoo("UYU=X", "1999-01-01")
    if len(y) == 0 or y.index.min() > INICIO + pd.Timedelta(days=10):
        if not os.path.exists(TC_CSV):
            desde = y.index.min().date() if len(y) else "nunca"
            raise SystemExit(
                f"Yahoo (UYU=X) solo tiene datos desde {desde}. Descargá el tipo de cambio "
                f"histórico (BCU o Alphacast) y guardalo como {TC_CSV} con columnas fecha, tc."
            )
        hist = leer_serie(TC_CSV, "tc")
        if len(y):
            hist = hist[hist.index < y.index.min()]
        y = pd.concat([hist, y]).sort_index()
    elif os.path.exists(TC_CSV):
        comparar_tc(y, leer_serie(TC_CSV, "tc"))
    return y


def comparar_tc(yahoo, oficial):
    """Muestra, en cada cierre de año, el TC de Yahoo contra el del CSV (BCU)."""
    fechas = [INICIO] + [pd.Timestamp(y, 12, 31) for y in range(INICIO.year, HOY.year)] + [HOY]
    filas = []
    for f in fechas:
        a, b = valor_en(yahoo, f), valor_en(oficial, f)
        filas.append({"fecha": f.date(), "Yahoo": round(a, 2), "CSV": round(b, 2),
                      "dif %": round((a / b - 1) * 100, 2)})
    print("\nComparación del tipo de cambio (Yahoo vs CSV):")
    print(pd.DataFrame(filas).to_string(index=False)); print()


def valor_en(serie, fecha):
    """Último dato disponible a esa fecha."""
    return serie[:fecha].iloc[-1]


def valor_desde(serie, fecha):
    """Primer dato disponible desde esa fecha (para valores iniciales)."""
    return serie[fecha:].iloc[0]


def tasa_vigente(tasas, fecha):
    """Tasa del mes de la última renovación (aniversario de INICIO) anterior a `fecha`."""
    n = fecha.year - INICIO.year - (1 if (fecha.month, fecha.day) < (INICIO.month, INICIO.day) else 0)
    renovacion = INICIO + pd.DateOffset(years=n)
    return valor_en(tasas, renovacion + pd.offsets.MonthEnd(0))


def capitalizar(tasas, monto, modo="anual"):
    """Saldo al cierre de cada año (el último año es parcial, hasta HOY)."""
    saldo, valores = monto, {}
    if modo == "anual":
        for y in range(INICIO.year, HOY.year + 1):
            ini = INICIO if y == INICIO.year else pd.Timestamp(y, 1, 1)
            fin = pd.Timestamp(y, 12, 31) if y < HOY.year else HOY
            aniv = pd.Timestamp(y, INICIO.month, INICIO.day)
            cortes = [ini] + ([aniv] if ini < aniv < fin else []) + [fin]
            for a, b in zip(cortes[:-1], cortes[1:]):
                saldo *= (1 + tasa_vigente(tasas, a) / 100) ** ((b - a).days / 365)
            valores[fin] = saldo
    else:  # mensual
        for fin_mes in pd.date_range(INICIO.replace(day=1), HOY + pd.offsets.MonthEnd(0), freq="ME"):
            r = valor_en(tasas, fin_mes) / 100 / 12
            frac = 1.0
            if fin_mes.year == HOY.year and fin_mes.month == HOY.month:
                frac = HOY.day / fin_mes.days_in_month
            saldo *= 1 + r * frac
            if fin_mes.month == 12 and fin_mes.year < HOY.year:
                valores[fin_mes] = saldo
        valores[HOY] = saldo
    return pd.Series(valores)


def calcular(tasa_pf, tc, tsy, spy):
    fechas = capitalizar(tsy, MONTO).index

    # 1) Plazo fijo en pesos -> USD (valuado al TC de cada fecha)
    pesos = capitalizar(tasa_pf, MONTO * valor_desde(tc, INICIO), RENOVACION_PF)
    inv1 = pd.Series({f: pesos.iloc[i] / valor_en(tc, f) for i, f in enumerate(fechas)})

    # 2) USD quietos
    inv2 = pd.Series(MONTO, index=fechas, dtype=float)

    # 3) Treasuries
    inv3 = capitalizar(tsy, MONTO)

    # 4) SPY con dividendos reinvertidos
    p0 = valor_desde(spy, INICIO)
    inv4 = pd.Series({f: MONTO * valor_en(spy, f) / p0 for f in fechas})

    df = pd.DataFrame({
        "Plazo fijo en $ (→ USD)": inv1,
        "USD en cuenta bancaria UY": inv2,
        f"Treasury ({TREASURY_SERIES})": inv3,
        "SPY (dividendos reinvertidos)": inv4,
    })
    df.index = df.index.year
    return df


def resumen(df):
    anios = (HOY - INICIO).days / 365
    ini = pd.Series(MONTO, index=df.columns)
    ret = pd.concat([ini.to_frame().T, df]).pct_change().iloc[1:]
    return pd.DataFrame({
        "Valor final (USD)": df.iloc[-1].round(0),
        "CAGR (%)": (((df.iloc[-1] / MONTO) ** (1 / anios) - 1) * 100).round(2),
        "Peor año (%)": (ret.min() * 100).round(1),
    })


COLORES = ["#1f77b4", "#7f7f7f", "#2ca02c", "#d62728"]   # plazo fijo, USD quieto, Treasury, SPY
ETIQUETAS = ["Plazo fijo en $", "USD en cuenta", "Treasury 3 años", "SPY"]
ANCHO, ALTO = 12, 6.27        # proporción 1,91:1 (formato horizontal de LinkedIn)


def nota_al_pie():
    return (f"2002: desde el 1/4 (9 meses). {HOY.year}: hasta el {HOY:%d/%m/%Y}.\n"
            f"Sin impuestos ni comisiones. Fuentes: BCU (tasas), FRED (Treasury), Yahoo Finance (SPY), {FUENTE_TC} (tipo de cambio).")


def miles(x):
    return f"{x:,.0f}".replace(",", ".")


def graficar(df):
    # ---------- Valor acumulado (con punto inicial y valores finales) ----------
    fechas = [pd.Timestamp(y, 12, 31) for y in df.index[:-1]] + [HOY]
    pl = df.copy()
    pl.index = fechas
    pl.loc[INICIO] = MONTO
    pl = pl.sort_index()

    fig, ax = plt.subplots(figsize=(ANCHO, ALTO))
    for col, color, etq in zip(df.columns, COLORES, ETIQUETAS):
        ax.plot(pl.index, pl[col], color=color, lw=2.6)
        final = pl[col].iloc[-1]
        ax.text(HOY + pd.Timedelta(days=90), final, f"{etq}\nUSD {miles(final)}",
                color=color, va="center", fontsize=10.5, fontweight="bold")
    ax.set_yscale("log")
    ticks = [10_000, 20_000, 50_000, 100_000]
    ax.set_yticks(ticks)
    ax.set_yticklabels([f"${t // 1000}k" for t in ticks])
    ax.yaxis.set_minor_formatter(plt.NullFormatter())
    ax.set_ylim(7_000, 135_000)
    ax.set_xlim(INICIO - pd.Timedelta(days=150), HOY + pd.Timedelta(days=1300))
    xt = [pd.Timestamp(y, 12, 31) for y in range(INICIO.year, HOY.year + 1, 2)]
    ax.set_xticks(xt)                       # cada marca = cierre (31/12) de ese año
    ax.xaxis.set_major_formatter(mdates.DateFormatter("%Y"))
    ax.spines["bottom"].set_bounds(mdates.date2num(INICIO - pd.Timedelta(days=150)), mdates.date2num(max(xt[-1], HOY)))
    ax.set_xlabel("Valores al cierre de cada año (31/12)")
    ax.grid(alpha=.3)
    ax.spines[["top", "right"]].set_visible(False)
    ax.set_title("¿En qué se convierten USD 10.000 invertidos el 1/4/2002?", fontsize=15, loc="left")
    ax.set_ylabel("Valor en USD (escala logarítmica)")
    fig.text(0.01, 0.008, nota_al_pie(), fontsize=8, color="#555555")
    fig.tight_layout(rect=(0, 0.07, 1, 1))
    fig.savefig("valor_acumulado.png", dpi=200); plt.close(fig)

    # ---------- Rentabilidad anual (sin la serie de USD quietos, que siempre es 0) ----------
    ini = pd.Series(MONTO, index=df.columns)
    ret = pd.concat([ini.to_frame().T, df]).pct_change().iloc[1:] * 100
    ret.index = df.index
    cols = [(c, k, e) for c, k, e in zip(df.columns, COLORES, ETIQUETAS) if "cuenta" not in e]
    ret = ret[[c for c, _, _ in cols]]
    ret.columns = [e for _, _, e in cols]

    fig, ax = plt.subplots(figsize=(ANCHO, ALTO))
    ret.plot.bar(ax=ax, width=.8, color=[k for _, k, _ in cols])
    ax.axhline(0, color="k", lw=.8)
    ax.set_ylim(-42, 46)
    ax.set_xlabel(""); ax.set_ylabel("Rentabilidad anual en USD (%)")
    ax.grid(alpha=.3, axis="y")
    ax.spines[["top", "right"]].set_visible(False)
    ax.legend(ncol=3, loc="upper center", frameon=False)
    ax.set_title("Rentabilidad anual en USD", fontsize=15, loc="left")
    fig.text(0.01, 0.008, nota_al_pie() + "\nEl inversor con USD en cuenta rinde 0% todos los años.",
             fontsize=8, color="#555555")
    fig.tight_layout(rect=(0, 0.07, 1, 1))
    fig.savefig("rentabilidad_anual.png", dpi=200); plt.close(fig)


if __name__ == "__main__":
    tasa_pf = leer_tasas(TASAS_CSV, COLUMNA_TASA)
    print(f"Tasa pasiva $: {tasa_pf.index.min().date()} → {tasa_pf.index.max().date()} "
          f"(última: {tasa_pf.iloc[-1]:.2f}%)")

    tc = cargar_tc()
    print(f"TC al inicio ({INICIO.date()}): {valor_desde(tc, INICIO):.2f} | "
          f"31/12/2003: {valor_en(tc, pd.Timestamp(2003, 12, 31)):.2f} | "
          f"último ({tc.index.max().date()}): {tc.iloc[-1]:.2f}  <- chequealos contra el BCU")

    url = f"https://fred.stlouisfed.org/graph/fredgraph.csv?id={TREASURY_SERIES}"
    tsy = pd.read_csv(url)
    tsy.columns = ["fecha", "tasa"]
    tsy["fecha"] = pd.to_datetime(tsy["fecha"])
    tsy["tasa"] = pd.to_numeric(tsy["tasa"], errors="coerce")
    tsy = tsy.dropna().set_index("fecha")["tasa"]

    spy = cerrar_yahoo("SPY", "2002-03-01")

    df = calcular(tasa_pf, tc, tsy, spy)
    print(df.round(0)); print(); print(resumen(df))
    df.to_csv("resultado_inversores.csv")
    graficar(df)