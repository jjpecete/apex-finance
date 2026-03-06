# Evaluación Extrema: Todo lo que está MAL en APEX v1

**Date:** 2026-03-04
**Status:** Critical Redesign Required
**Resultado:** 11 problemas fundamentales identificados. Rediseño de estrategia necesario.

---

## La pregunta que debemos responder

No es "¿cómo mejoramos un 5%?". Es: **"¿Estamos construyendo el sistema equivocado desde la base?"**

Después de cuestionar cada decisión del PRD contra la evidencia académica más reciente, la respuesta es: **parcialmente sí**. El esqueleto es bueno (híbrido determinista + LLM, regime detection, risk management estricto), pero la estrategia tiene problemas estructurales que la investigación nos obliga a corregir.

---

## Los 11 Problemas Fundamentales

### Problema 1: Estamos usando las mismas señales que todo el mundo

**MACD+RSI está en la plataforma de CADA broker del planeta.** Cada trader retail puede ver exactamente las mismas señales que nosotros. Un estudio de 606,422 trades confirmó que MACD es un indicador "lagging" con valor limitado como señal standalone ([Liberated Stock Trader](https://www.liberatedstocktrader.com/macd-indicator/)).

**¿Dónde está nuestro edge si usamos los mismos indicadores que el 100% del mercado?**

El régimen-conditional MACD ayuda (win rate sube a 65-80% en trending vs 50-55% general), pero el alpha base está siendo arbitrado progresivamente. Hsu, Taylor & Wang (2016) documentaron esto en 21,000+ reglas técnicas, 30 monedas, 45 años.

**Conclusión:** MACD+RSI debe ser UNO de varios componentes, no la señal principal.

---

### Problema 2: Un par, una estrategia = un punto de fallo

**Evidencia demoledora:**
- **Dalio's "Holy Grail":** 15 streams no correlacionados reducen volatilidad 80%. 7 streams con 10% correlación la reducen 50%. ([Investors Journal](https://www.investorsjournal.org/post/holy-grail-dalio))
- **Millennium Management:** 330+ pods no correlacionados. 14% anualizado desde 1989. ([Substack](https://navnoorbawa.substack.com/p/millennium-managements-multi-strategy))
- **Medallion Fund:** 50.75% win rate pero millones de trades en miles de instrumentos → 66% retorno anual. ([Of Dollars and Data](https://ofdollarsanddata.com/medallion-fund/))

**Nuestro sistema:** 1 estrategia × 1 par = máxima fragilidad.

**El camino más probado para aumentar la probabilidad de éxito NO es mejorar una señal del 55% al 60% (extremadamente difícil). Es ejecutar múltiples estrategias no correlacionadas simultáneamente (probado durante décadas).**

---

### Problema 3: Ignoramos efectos time-of-day documentados

**Krohn, Mueller & Whelan (2024, Journal of Finance)** — paper publicado en la revista financiera más prestigiosa del mundo:

- USD traza un **patrón W intradiario** alrededor de los FX fixes
- **London Fix (16:00 GMT):** USD aprecia ~1.7 bps/día antes (t-stat 4.1), **reversa** ~1.9 bps/día después (t-stat 5.5)
- 21 años de datos, 9 monedas
- Swings diarios > USD 1 billion en notional

**Nuestro sistema:** Ejecución a las 00:00, 04:00, 08:00, 12:00, 16:00, 20:00 UTC sin consideración de timing. Ejecutamos con la misma probabilidad a las 3 AM (spread ancho, baja liquidez) que a la 1 PM (London-NY overlap, spread mínimo).

**También documentado:**
- EUR tiende a **depreciarse durante horas europeas** y apreciarse fuera (Breedon & Ranaldo 2013, Journal of Money, Credit and Banking)
- Efecto intraday-of-week: USD se aprecia lun/mar, EUR se aprecia mié-vie ([ScienceDirect](https://www.sciencedirect.com/science/article/abs/pii/S1566014119302031))
- **Spreads London-NY overlap:** 0.1-0.3 pips vs Asian session: 0.5-1.5 pips

---

### Problema 4: Nuestro manejo de eventos está AL REVÉS

**Diseño actual:** No operar 4 horas antes de eventos high-impact.

**La evidencia dice lo contrario:**

- **Andersen et al. (2003, American Economic Review):** Las sorpresas macro producen jumps condicionales medibles en FX. Bad news tiene más impacto que good news (asimétrico).
- **Conrad & Lamla (2010, Journal of Money, Credit and Banking):** Comunicación ECB mueve EUR/USD significativamente dentro de 30 minutos.
- **Yamada & Ito (2022):** La ventana de ajuste completo es -20 min a +3 horas.
- **Evidencia sobre pre-evento:** La volatilidad pre-evento es típicamente **MENOR** que la normal (el mercado espera). El spread mediano durante CPI releases fue **17% menor** que en otros momentos.

**Nuestro blackout de 4 horas nos saca voluntariamente de los períodos con MAYOR signal-to-noise.**

**Diseño correcto:**
- Pre-evento: reducir a 30 minutos de blackout (no 4 horas)
- Post-evento (0-5 min): observar, no operar (ruido alto)
- Post-evento (5 min - 3 horas): **VENTANA OBJETIVO** — máximo signal-to-noise
- Solo operar cuando |sorpresa estandarizada| > 1 SD (filtrar ruido de sorpresas pequeñas)

---

### Problema 5: El LLM está subutilizado — su verdadero edge no es debatir

**Cómo usamos el LLM ahora:** Interpretar datos, debatir bull/bear, modular confianza ±20%.

**Dónde el LLM tiene edge REAL y probado:**

1. **Clasificación hawkish/dovish en tiempo real durante press conferences del ECB/Fed** — 80%+ accuracy con GPT-4/Llama-3-70B ([BIS WP 1215](https://www.bis.org/publ/work1215.pdf)). Un sistema cuantitativo NO puede procesar una conferencia de prensa de 45 minutos de Lagarde. Un LLM lo hace en segundos.

2. **Detección de TEMAS que enfatizan los bancos centrales** — No solo "hawkish/dovish" sino "hawkish en QUÉ". Fortes & Le Guenedal (2021) mostraron que temas más allá de política monetaria (estabilidad financiera, crecimiento) también impulsan EUR/USD. **Mejora de 2.5% en modelos** ([SSRN](https://papers.ssrn.com/sol3/papers.cfm?abstract_id=3791244)).

3. **Nowcasting mejorado con texto** — ECB WP 3063 demostró que sentiment scores de ChatGPT de comunicados PMI **mejoran significativamente** los nowcasts de PIB de la eurozona ([ECB](https://www.ecb.europa.eu/pub/pdf/scpwps/ecb.wp3063~f88c72b213.en.pdf)).

**El LLM NO debería ser solo un modulador. Debería ser una FUENTE DE DATOS (hawkish/dovish scores, topic analysis, nowcast enhancements) que alimenta el engine determinista.**

**Advertencia crítica:** ChatGPT tiene un **sesgo dovish pronunciado** en clasificaciones FOMC (Mantion et al. 2024, [SSRN](https://papers.ssrn.com/sol3/papers.cfm?abstract_id=4769112)). Necesitamos calibrar o usar modelos específicos (CB-LMs del BIS).

---

### Problema 6: No tenemos componente de carry

**El carry trade tiene Sharpe ~0.91 diversificado** (Burnside et al., NBER). Es una de las anomalías más documentadas en FX.

**Problema:** Carry en un solo par (EUR/USD) no funciona como estrategia standalone — necesita diversificación.

**Solución:** No lo usamos como estrategia standalone, sino como **modulador de convicción**:
- Cuando carry favorece la dirección de nuestra señal → boost position size
- Cuando carry se opone → reducir position size
- Esto es algo que NADIE implementa en sistemas retail de swing trading

---

### Problema 7: No tenemos barbell strategy

**Evidencia robustísima:**
- Correlación rolling 252 días entre trend-following y mean-reversion: **-0.05** (prácticamente no correlacionados)
- Sharpe combinado: **0.91** vs ~0.5-0.7 individual ([Price Action Lab](https://www.priceactionlab.com/Blog/2023/02/combining-trend-following-mean-reversion/))
- Hurst, Ooi & Pedersen confirman en 100+ años de datos ([Yale/AQR](https://fairmodel.econ.yale.edu/ec439/hurst.pdf))

**Nuestro sistema actual:** En TRENDING usamos trend-following. En RANGING usamos mean-reversion. Pero NO como estrategias independientes con presupuestos de riesgo separados. Las tratamos como una sola estrategia adaptativa.

**Diseño correcto:** Dos "patas" con risk budgets independientes:
- Pata A: Trend-following (4H MACD+RSI en trending) — 1% risk/trade
- Pata B: Mean-reversion (1H Bollinger+RSI contra niveles) — 1% risk/trade
- Pueden tomar posiciones simultáneas (incluso opuestas intra-swing)

---

### Problema 8: Position sizing estático en lugar de volatility targeting

**Man Group Research:** Volatility targeting mejora Sharpe ratios y reduce tail risk. El mecanismo: el "leverage effect" (correlación negativa entre retornos y cambios de volatilidad) introduce un momentum overlay implícito. ([Man Group](https://www.man.com/insights/the-impact-of-volatility-targeting))

**Research Affiliates (Financial Analysts Journal):** Ajustar exposición solo en extremos de volatilidad **consistentemente mejora Sharpe y reduce drawdowns** con bajo turnover. ([FAJ](https://www.tandfonline.com/doi/full/10.1080/0015198X.2020.1790853))

**Nuestro sistema:** Risk fijo de 2% por trade. No importa si ATR está en mínimos históricos o en máximos.

**Diseño correcto:** Volatility targeting a 10% anualizado + Half-Kelly rolling basado en performance trailing.

---

### Problema 9: No usamos información de opciones

**Documentado:**
- **IV term structure slope** predice retornos de divisas (Della Corte, Kozhan & Neuberger 2021, Journal of Financial Economics). Steep term structure = retornos negativos esperados. ([ScienceDirect](https://www.sciencedirect.com/science/article/abs/pii/S0304405X20302385))
- **Volatility risk premium** (implied vol - realized vol) tiene poder predictivo para currency returns (Ornelas, BCB Working Paper). ([BCB](https://www.bcb.gov.br/pec/wps/ingl/wps454.pdf))
- **25-delta risk reversals** contienen información sobre la dirección esperada, pero con timing impreciso. Mejor como filtro.

**Nuestro sistema:** Zero datos de opciones.

**Datos accesibles:**
- CME EUR/USD options → implied vol, risk reversals (via Nasdaq Data Link o CME DataMine)
- EUVIX (Euro FX Volatility Index) cuando esté disponible

---

### Problema 10: 75 trades/año = nunca validamos estadísticamente

Ya documentado en strategy-validation.md: 55% win rate necesita 400 trades (5.3 años a 75/año).

**La solución NO es degradar la señal para hacer más trades.** La solución es:

1. **Multi-timeframe entry (meta-labeling de Lopez de Prado):** 4H determina dirección, 1H determina si tomar el trade. Esperado: ~110-150 trades/año.
2. **Añadir pata event-driven:** ~30-50 trades/año adicionales.
3. **Añadir pata mean-reversion independiente:** ~50-80 trades/año.
4. **Total: ~190-280 trades/año** → validación en ~2 años.

---

### Problema 11: No explotamos nuestra ventaja real como retail

**Lo que las instituciones tienen y nosotros NO:**
- Order flow (información 2x más valiosa que retail, per la investigación)
- Co-location (microsegundos vs nuestros 10-30ms)
- Prime brokerage (spreads 0.1 pip vs nuestros 0.5-1.5 pip)
- Teams de 50+ quants

**Lo que nosotros tenemos y las instituciones NO:**
1. **No market impact** — podemos ejecutar cualquier estrategia sin mover el mercado. Estrategias demasiado pequeñas para instituciones SON nuestro espacio.
2. **No presión de rendimiento trimestral** — podemos aguantar drawdowns de 18 meses sin que nos despidan. La "patience premium" es real.
3. **Podemos ejecutar nichos** — calendarios, turn-of-month, estrategias con <$50M de capacidad.
4. **LLMs como equalizer** — un solo developer con Claude/GPT-4 puede hacer análisis que antes necesitaba un equipo de research.

---

## Lo que DEBEMOS cambiar

### De → A

| Aspecto | APEX v1 (actual) | APEX v2 (propuesto) |
|---|---|---|
| **Estructura** | 1 estrategia, 1 par | Portfolio de 3 estrategias + carry overlay |
| **Frecuencia** | 75 trades/año | 190-280 trades/año |
| **Ejecución** | Cada 4H fijo | Scheduled (4H) + Event-driven + Time-of-day aware |
| **Señal principal** | MACD+RSI | Multi-factor ensemble (técnico + macro + evento + NLP) |
| **LLM rol** | Modulador ±20% | Fuente de datos (CB analysis) + modulador |
| **Eventos** | Evitar 4h antes | Targetear 5min-3h después (|surprise| > 1 SD) |
| **Position sizing** | 2% fijo | Volatility targeting + Half-Kelly rolling |
| **Timing** | Sin preferencia horaria | London-NY overlap preferido, London fix timing |
| **Opciones data** | Ninguno | IV term structure + risk reversals como filtros |
| **Carry** | No considerado | Modulador de convicción |
| **Validación** | 5+ años | ~2 años (3x más trades) |

---

## Las 3 Estrategias del Portfolio APEX v2

### Estrategia A: Trend-Following Mejorado (evolución del actual)
- **Señal:** 4H determina dirección (macro + regime + MACD+RSI), 1H refina entry (meta-labeling)
- **Regime:** Solo en TRENDING
- **Timing:** Preferencia por London-NY overlap. Short EUR: horas europeas (Breedon & Ranaldo). Long EUR: post-London fix (Krohn et al.)
- **Trades/año:** ~100-120
- **Risk budget:** 1% per trade (independiente)

### Estrategia B: Mean-Reversion (nueva, independiente)
- **Señal:** Bollinger Bands + RSI extremos en RANGING regime
- **Timeframe:** 1H con 4H como filtro
- **Entry:** Fade extremes en dirección del macro bias
- **Trades/año:** ~50-80
- **Risk budget:** 1% per trade (independiente)

### Estrategia C: Event-Driven (nueva)
- **Trigger:** High-impact macro release con |standardized surprise| > 1 SD
- **LLM role:** Real-time hawkish/dovish classification de ECB/Fed communication
- **Window:** 5min - 3h post-evento
- **Asymmetry:** Posición mayor en negative surprises (documentado mayor impacto)
- **Trades/año:** ~30-50
- **Risk budget:** 1.5% per trade (mayor porque el edge es más fuerte)

### Overlay: Carry Conviction
- No es una estrategia standalone
- Cuando rate differential favorece dirección → boost size 20%
- Cuando se opone → reduce size 20%

### Overlay: Sentiment Filter
- COT extremos (>90th / <10th percentile) como contrarian filter
- Retail sentiment extremos (>80% un lado) como contrarian confirmation
- IV term structure slope como directional bias

---

## Impacto esperado en probabilidad de éxito

| Mejora | Impacto estimado en Sharpe | Fuente |
|---|---|---|
| Multi-strategy (barbell) | +24% Sharpe vs single strategy | Clenow (2019), correlación 0.3 |
| Event-driven leg | +15-20% más trades con mayor edge | Andersen et al. (2003) |
| Time-of-day execution | Reduce costes ~25% (mejor spread) | Krohn et al. (2024), Ito & Hashimoto (2006) |
| Volatility targeting | +10-15% Sharpe improvement | Man Group Research, Research Affiliates |
| LLM como fuente de datos | +2.5% model improvement | Fortes & Le Guenedal (2021) |
| Meta-labeling (4H→1H) | +15-30% Sharpe improvement | Lopez de Prado (2018) |
| 3x más trades | Validación en 2 años vs 5+ | Bailey & Lopez de Prado (2014) |

**Probabilidad revisada de rentabilidad consistente:**
- APEX v1: ~25-30%
- APEX v2 (con todas las mejoras): ~35-45%

**No es 80%. No es 60%. Pero es significativamente mejor que el 25-30% original, y está respaldado por evidencia de las fuentes más rigurosas de la academia financiera.**

---

## Fuentes principales de esta evaluación

### Papers publicados en top journals
- Krohn, Mueller & Whelan (2024). "Foreign Exchange Fixings and Returns around the Clock." *Journal of Finance* 79(1). [Link](https://onlinelibrary.wiley.com/doi/10.1111/jofi.13306)
- Andersen, Bollerslev, Diebold & Vega (2003). "Micro Effects of Macro Announcements." *American Economic Review* 93(1). [Link](https://www.aeaweb.org/articles?id=10.1257/000282803321455151)
- Breedon & Ranaldo (2013). "Intraday Patterns in FX Returns and Order Flow." *Journal of Money, Credit and Banking*. [Link](https://onlinelibrary.wiley.com/doi/abs/10.1111/jmcb.12032)
- Conrad & Lamla (2010). "High-Frequency EUR-USD Response to ECB Communication." *Journal of Money, Credit and Banking* 42(7). [Link](https://www.researchgate.net/publication/227452958)
- Moskowitz, Ooi & Pedersen (2012). "Time Series Momentum." *Journal of Financial Economics*. [Link](https://www.sciencedirect.com/science/article/pii/S0304405X11002613)
- Burnside et al. (2008). "Carry Trades and Currency Crashes." *NBER Macroeconomics Annual*. [Link](https://www.journals.uchicago.edu/doi/full/10.1086/593088)
- Della Corte, Kozhan & Neuberger (2021). "Cross-Section of Currency Volatility Premia." *JFE*. [Link](https://www.sciencedirect.com/science/article/abs/pii/S0304405X20302385)
- Yamada & Ito (2022). "Price Discovery and Liquidity Recovery." *Journal of International Money and Finance*. [Link](https://www.sciencedirect.com/science/article/pii/S0261560621001534)

### Working papers y research institucional
- BIS Working Paper 1215 — CB-LMs: Language Models for Central Banking. [Link](https://www.bis.org/publ/work1215.pdf)
- ECB Working Paper 3063 — Enhancing GDP Nowcasts with Text. [Link](https://www.ecb.europa.eu/pub/pdf/scpwps/ecb.wp3063~f88c72b213.en.pdf)
- Fed FEDS Notes — Using GenAI for FOMC Analysis (2024). [Link](https://www.federalreserve.gov/econres/notes/feds-notes/using-generative-ai-models-to-understand-fomc-monetary-policy-discussions-20241206.html)
- IMF WP 2025/109 — "From Text to Quantified Insights." [Link](https://www.imf.org/en/publications/wp/issues/2025/06/06/from-text-to-quantified-insights-a-large-scale-llm-analysis-of-central-bank-communication-567522)
- Fortes & Le Guenedal (2021). "Tracking ECB's Communication." [SSRN](https://papers.ssrn.com/sol3/papers.cfm?abstract_id=3791244)
- Hansen & McMahon (2016). "Shocking Language." [SSRN](https://papers.ssrn.com/sol3/papers.cfm?abstract_id=2717790)
- Man Group — The Impact of Volatility Targeting. [Link](https://www.man.com/insights/the-impact-of-volatility-targeting)

### Libros de referencia
- Lopez de Prado (2018). *Advances in Financial Machine Learning*. Wiley. Capítulos de meta-labeling, CPCV, bet sizing.
- Clenow (2019). *Trading Evolved*. Multi-strategy portfolio construction.
- Hurst, Ooi & Pedersen. "A Century of Evidence on Trend-Following." [AQR](https://fairmodel.econ.yale.edu/ec439/hurst.pdf)
