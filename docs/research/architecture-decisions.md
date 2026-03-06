# Architecture Decision Records (ADR) — APEX

**Date:** 2026-03-04
**Status:** Accepted

Este documento justifica cada decisión técnica y estratégica del proyecto APEX, explicando por qué se eligió cada opción y por qué se descartaron las alternativas.

---

## ADR-001: Estrategia de Trading — Swing Trading sobre Scalping/Intraday/Position

### Decisión
Swing trading (operaciones de 1-5 días) en timeframes de 4H y 1D.

### Alternativas consideradas

| Estrategia | Pros | Contras | Razón de descarte |
|---|---|---|---|
| **Scalping (1m-15m)** | Muchas oportunidades diarias | Requiere tick data streaming, latencia <100ms, TB de datos, spread cuesta mucho en timeframes cortos | Infraestructura costosa y compleja. Los LLMs son demasiado lentos (~10-30s por análisis) para scalping. |
| **Intraday (15m-4h)** | Buen equilibrio señal/ruido | Requiere streaming en tiempo real, decisiones rápidas, más costoso en API calls | Los LLMs pueden no completar el análisis antes de que la oportunidad pase. Requiere monitoreo constante. |
| **Swing (4H-1D)** ✅ | Tiempo suficiente para análisis multi-agente, menor ruido, menores costes de datos | Menos operaciones (50-100/año), requiere paciencia | **Elegida.** Timeframe ideal para que los agentes debatan con datos completos. 30-45s de análisis es insignificante en una operación que dura días. |
| **Position (1D-1W+)** | Menor ruido, datos diarios suficientes | Muy pocas operaciones (<20/año), requiere capital mayor para aguantar drawdowns | Demasiado pocas oportunidades para iterar y mejorar el sistema. El aprendizaje por reflexión necesita volumen de trades. |

### Evidencia académica
- Schulmeister (2009): Trading técnico en EUR/USD es "exclusivamente rentable explotando tendencias persistentes" — swing trading captura estas tendencias.
- Meese & Rogoff (1983): Fundamentales no predicen a corto plazo (<1 semana) — esto invalida scalping basado en macro.
- La mayoría de frameworks multi-agente (TradingAgents, FinCon) operan en timeframes diarios.

---

## ADR-002: Par único (EUR/USD) sobre multi-pair

### Decisión
Operar exclusivamente EUR/USD en v1.

### Justificación
1. **Foco de especialización:** Los papers muestran que MACD es profitable en EUR/USD específicamente pero NO en GBP/USD, USD/CHF ni USD/JPY (Yazdi & Lashkari 2013). Cada par tiene comportamientos diferentes.
2. **EUR/USD es el par más líquido del mundo:** 24% del volumen diario forex (~$7.5 trillion). Menor spread, mayor liquidez, más datos disponibles.
3. **Simplicidad de datos:** Un par = menos APIs, menos storage, menor coste de LLM.
4. **Todos los datos macro relevantes son US + EU:** No necesitamos datos de otros países.
5. **Validación antes de escalar:** Mejor probar que el sistema funciona en un par antes de añadir complejidad.

### Alternativas descartadas
- **GBP/USD:** Más volátil, Brexit noise, menos estudiado en literatura multi-agente.
- **USD/JPY:** Carry trade dynamics diferentes, intervención del BoJ impredecible.
- **Multi-pair con correlación:** HedgeAgents muestra beneficios del cross-asset hedging, pero añade complejidad prematura para v1.

---

## ADR-003: Arquitectura híbrida (determinista + LLM) sobre LLM-only

### Decisión
Capa determinista para todas las decisiones cuantitativas. LLM solo para interpretación, debate y reflexión.

### Problema con LLM-only
Los papers documentan limitaciones críticas:

1. **ATLAS (2025):** "Reflection-based feedback fails to provide systematic gains when feedback is delayed and noisy." El trading produce feedback ruidoso por naturaleza.
2. **TradingAgents (2024):** Sharpe ratios de 5.6-8.2 son "extremely suspicious and likely indicate overfitting or a cherry-picked period" — 3 stocks, 5 meses. No validado en forex.
3. **Meese-Rogoff (1983):** Si los modelos econométricos no pueden predecir forex a corto plazo después de 40 años de investigación, un LLM no va a ser mejor en cálculos numéricos.
4. **Alucinaciones:** Un LLM puede decir "RSI está en 72 indicando sobrecompra" cuando el RSI real es 45. No hay forma de verificar esto si el LLM también genera los números.

### Justificación de la arquitectura híbrida

| Tarea | ¿Quién? | ¿Por qué? |
|---|---|---|
| Calcular RSI, MACD, EMA | **Código** | Matemáticas exactas, reproducibles, auditables |
| Detectar régimen (HMM) | **Código** | Modelo estadístico validado (Engel & Hamilton 1990) |
| Calcular position size | **Código** | Fórmula Kelly, no admite interpretación |
| Calcular SL/TP | **Código** | ATR × multiplicador, determinista |
| Interpretar noticias del BCE | **LLM** | NLP es el punto fuerte de los LLMs |
| Debatir bull/bear | **LLM** | Argumentación estructurada con datos reales |
| Contextualizar datos macro | **LLM** | Narrativa y conexión entre datos |
| Reflexionar post-trade | **LLM** | Análisis cualitativo de lo que funcionó |

### Regla crítica de diseño
> **El LLM puede modular la confianza de la señal ±20%, pero NUNCA puede invertir la dirección.** Si el engine dice SELL, el LLM puede reducir confianza a 0.40 (→ SKIP), pero no puede cambiarlo a BUY.

---

## ADR-004: LangGraph sobre CrewAI / AutoGen

### Decisión
LangGraph como framework de orquestación de agentes.

### Comparativa

| Criterio | LangGraph | CrewAI | AutoGen |
|---|---|---|---|
| State management | Explícito con reducers + checkpointers | Básico (ChromaDB + SQLite) | Solo historial de conversación |
| Audit trail | Built-in via PostgresSaver | Manual | No |
| Producción | v1.0 estable, runtime oficial de LangChain | Medio | **Maintenance mode** (Microsoft lo abandonó) |
| Debate pattern | Implementable con conditional edges | Task delegation | Nativo (grupo chat) |
| Curva de aprendizaje | Alta (state machines) | Baja | Media |
| Paralelismo | Nativo (nodos paralelos) | Limitado | Limitado |

### Razón principal
1. **TradingAgents usa LangGraph** — es el framework más probado en el dominio financiero.
2. **Checkpointing nativo** — cada estado del grafo se persiste automáticamente. Si algo falla, podemos ver exactamente en qué paso y con qué datos.
3. **AutoGen está en maintenance mode** — Microsoft lo reemplazó con su Agent Framework. Riesgo alto de abandono.
4. **CrewAI es 40% más rápido** para prototipar, pero carece de la robustez necesaria para un sistema que gestiona decisiones financieras.

---

## ADR-005: OANDA + FRED/ECB sobre Massive.com-only o Alpha Vantage-only

### Decisión
OANDA v20 para precios + ejecución, FRED para macro US, ECB para macro EU, Finnhub para calendario.

### Por qué OANDA y no solo Massive.com

| Criterio | OANDA | Massive.com |
|---|---|---|
| Precio | Gratis (practice account) | $49/mes |
| Ejecución de trades | ✅ Sí (broker integrado) | ❌ No (solo datos) |
| EUR/USD histórico | Desde ~2005 | Desde 2009 |
| XAU_USD, Bonos | ✅ Sí | ✅ Sí |
| Technical indicators API | ❌ No (calcular localmente) | ✅ Built-in |
| Economy endpoints | ❌ No | ✅ Sí (inflation, yields, labor) |
| DXY | ❌ No | No confirmado |

**Conclusión:** OANDA es obligatorio como broker para paper trading y ejecución. Massive.com es útil pero no esencial cuando ya tenemos FRED + ECB gratis. Si en el futuro queremos simplificar APIs, Massive.com podría reemplazar FRED/ECB, pero a $49/mes.

### Por qué no Alpha Vantage solo
- Free tier: **25 requests/día** — completamente insuficiente para un sistema que hace 22+ API calls por ciclo cada 4 horas.
- Sin broker integrado.
- Sin streaming WebSocket en free tier.

### Por qué no Yahoo Finance (yfinance)
- TradingAgents lo usa como default, pero:
- Rate limiting agresivo sin API oficial
- Datos forex inconsistentes (no es la fuente primaria)
- Sin ejecución de trades
- OANDA es fuente primaria de forex

---

## ADR-006: PostgreSQL sobre TimescaleDB / InfluxDB / SQLite

### Decisión
PostgreSQL estándar.

### Justificación por volumen de datos

Swing trading en EUR/USD genera:
- ~2,200 velas H4/año
- ~250 velas 1D/año
- ~52 COT reports/año
- ~1,500 eventos económicos/año
- ~100 señales/año
- ~3,600 artículos de noticias/año

**Total estimado: <10,000 filas/año de datos core.** Con 10 años de histórico: <100,000 filas.

Esto es trivial para cualquier base de datos. TimescaleDB (diseñada para billones de time-series) es overkill. InfluxDB (diseñada para IoT/streaming) no aplica.

| Opción | Pro | Contra | Decisión |
|---|---|---|---|
| **PostgreSQL** ✅ | Full SQL, JOINs, excelente ecosistema Python, fácil de deployar | No optimizado para time-series puro | **Elegido.** Nuestro volumen no requiere optimización time-series. |
| **TimescaleDB** | Continuous aggregates, compresión, hypertables | Requiere extensión, overhead de gestión | Overkill. Reservar para v2 si escalamos a multi-pair. |
| **InfluxDB** | Ultra-rápido para writes de streaming | Sin SQL completo, sin JOINs nativos, query language diferente | No aplica. No hacemos streaming. |
| **SQLite** | Zero-config, archivo único | Sin concurrencia, limitaciones en queries complejas | Demasiado limitado para JOINs entre señales-trades-reflections. |
| **Parquet files** | Perfecto para backtesting bulk | No es una base de datos, sin queries ad-hoc | Complementario (usar para backtest data export). |

---

## ADR-007: HMM para detección de régimen sobre ADX-only / ML clustering

### Decisión
Hidden Markov Model de 2 estados como detector primario, ADX como confirmación secundaria.

### Evidencia

1. **Engel & Hamilton (1990):** Paper seminal que demostró que DEM/USD (pre-EUR/USD) sigue un modelo de Markov de 2 estados. Replicado múltiples veces.
2. **Charles University (2024):** Aplicó HMM a EUR/USD 2010-2024, confirmó 2 estados distintos (calma/turbulencia).
3. **Ayodeji (2016):** Probó 3 estados — marginal improvement. 2 estados son suficientes para USD/EUR.

### ADX como secondary (no primary)
- ADX es ampliamente usado (ADX > 25 = trending), pero:
- **"Unreliable in isolation"** — puede quedarse <25 en mercados claramente tendenciales
- **False spikes** en rangos
- Mejor como **confirmación** del HMM

### Alternativas descartadas
- **ML clustering (hierarchical):** Market Regime Detection via Realized Covariances (2022) mostró resultados buenos, pero requiere más datos y computación. HMM es más simple y ampliamente validado en forex.
- **LSTM/deep learning para regímenes:** Overfitting risk alto, requiere GPU, no demostrado ser superior a HMM en EUR/USD.
- **Bollinger Band Width solo:** Indica volatilidad pero no dirección. Complementario, no sustituto.

---

## ADR-008: BM25 Memory sobre Vector DB / FAISS

### Decisión
BM25 lexical matching (rank-bm25 library) para memoria de agentes.

### Justificación

1. **TradingAgents usa BM25** con 5 memorias separadas — probado en producción.
2. **Zero infrastructure:** No necesita embedding model, no necesita API calls, no necesita servidor de vector DB.
3. **Datos financieros son term-heavy:** "EUR/USD", "ECB rate decision", "NFP miss", "50 bps cut", "MACD bearish cross" — estos son matches lexicales exactos donde BM25 excels.
4. **Speed:** Instantáneo para miles de documentos. No necesitamos millisegundos pero sí simplicidad.

### Cuándo migrar a hybrid (BM25 + vector)
Cuando tengamos >100 memorias y observemos que BM25 falla en recuperar situaciones semánticamente similares pero lexicalmente diferentes (e.g., "mercado en caída" vs "bearish correction").

### Alternativas descartadas
- **FAISS + embeddings (FinMem approach):** Más sofisticado (layered memory con decay), pero over-engineered para v1. FinMem es un single-agent system, no multi-agent.
- **ChromaDB (CrewAI approach):** Requiere embedding model, añade dependencia, no probado mejor que BM25 para datos financieros.
- **Pinecone/Qdrant:** Hosted vector DBs — coste innecesario, latencia de red, para <1000 documentos.

---

## ADR-009: MACD+RSI combinado sobre indicadores individuales

### Decisión
MACD(12,26,9) + RSI(14) como señal técnica principal en régimen TRENDING.

### Evidencia directa

1. **Chio (2022):** MACD solo → win rate **<50%**. MACD+RSI combinado → win rates de **78%, 84%, 86%** en tres índices. "MACD+RSI had the highest mean return and positive skewness."
2. **Yazdi & Lashkari (2013):** MACD profitable en EUR/USD específicamente ($8,068 neto en 10 años), pero NO en GBP/USD, USD/CHF ni USD/JPY.

### Indicadores descartados como señal principal

| Indicador | Razón de descarte | Evidencia |
|---|---|---|
| **Bollinger Bands solo** | 2% win rate en backtest fundamental | Su (2023, Atlantis Press) |
| **RSI solo** | Below 50% win rate como señal aislada | Múltiples studies |
| **Moving Average crossover solo** | Profitabilidad declinante con el tiempo | Qi & Wu 2006; Hsu et al. 2016 |
| **Stochastic solo** | Similar a RSI, mejor como complemento en ranging | Practitioner consensus |
| **Fibonacci** | Subjetivo (¿dónde empieza el swing?), no testeable | No hay backtest riguroso |
| **Pivot Points** | Institucionales los miran, pero igual de subjetivo | No hay evidencia académica sólida |

### Indicadores retenidos como complementarios

| Indicador | Uso | Régimen |
|---|---|---|
| EMA 50/200 | Dirección de tendencia (no señal de entry) | TRENDING |
| ADX(14) | Fuerza de tendencia + confirmación de régimen | Todos |
| ATR(14) | Position sizing y stop-loss (no señal) | Todos |
| Bollinger Bands | Entry/exit en RANGING (con filtro de régimen) | RANGING only |
| Stochastic(14,3,3) | Sobrecompra/sobreventa en RANGING | RANGING only |

---

## ADR-010: COT como filtro direccional, NO como señal de timing

### Decisión
Usar COT net speculative position como **filtro contrario** (percentil 52 semanas), no como señal de entrada.

### Evidencia
1. **Bessembinder & Chan (1992):** Commercial hedgers tienen "superior forecasting ability" comparado con especuladores. Estadísticamente significativo **en niveles extremos**.
2. **EarnForex backtests:** COT strategies son profitable "in long-term perspective" pero con "significant drawdowns."
3. **Lag de 3 días:** Data del martes publicada el viernes → inútil para timing preciso.
4. **Frecuencia semanal:** Solo 52 data points/año → no puede ser señal primaria.

### Cómo lo usamos
- Si COT net spec está en >90th percentile (extremely long EUR): **filtro contrario** → reduce probabilidad de señal BUY, no genera señal SELL por sí solo.
- Si COT net spec está en <10th percentile (extremely short EUR): reduce probabilidad de señal SELL.
- Entre percentiles 10-90: neutral, no afecta la señal.

---

## ADR-011: Retail sentiment como confirmación, NO como señal

### Decisión
Myfxbook retail long/short ratio como dato informativo para los agentes LLM, no como input del signal engine.

### Evidencia
- **ForexFactory debate (2024):** "Price is inversely correlated to retail positioning on higher timeframes, but not predictive in any way."
- No hay paper académico que demuestre predictive power estadísticamente significativo del retail sentiment.
- Myfxbook data es sesgada (solo usuarios de Myfxbook, no todo el mercado retail).

### Cómo lo usamos
- Los agentes LLM reciben el dato ("72% retail está long EUR/USD").
- Puede contribuir al contexto del debate bull/bear.
- NO es input directo del composite signal generator.

---

## ADR-012: No usar tick volume como señal

### Decisión
No usar tick volume de OANDA como proxy de volumen real.

### Evidencia
1. **Casper Marney study:** Claims "90% correlation" con volumen real, pero:
2. **Counter-evidence:** "Mostly uncorrelated with real volume in the futures market."
3. **Broker-dependent:** Diferentes brokers muestran diferentes tick volumes para el mismo periodo.
4. **Forex es OTC:** No existe volumen centralizado. Tick count de OANDA refleja actividad de clientes de OANDA, no del mercado.

### Alternativa elegida
CME EUR/USD futures volume (via Nasdaq Data Link, `CHRIS/CME_EC1`) como proxy más confiable. Pero usarlo solo como dato informativo, no como input del signal engine, porque:
- No hay paper que demuestre que CME futures volume predice movimientos de EUR/USD spot.
- Es un dato adicional para que los agentes LLM contextualicen.

---

## ADR-013: No usar DXY como señal "leading"

### Decisión
DXY (Dollar Index) como dato contextual, no como señal predictiva.

### Justificación
- EUR/USD constituye el **57.6%** del DXY basket.
- Correlación de **-0.97** → casi perfecta inversión.
- Esto es **tautológico**: DXY se mueve porque EUR/USD se mueve, no al revés.
- Usar DXY para predecir EUR/USD es como usar la temperatura en Celsius para predecir la temperatura en Fahrenheit.

### Cómo lo usamos
- Solo RSI extremos del DXY (>70 o <30) como señal de posible reversión.
- Dato informativo para agentes LLM.
- NO es input directo del composite signal generator (excepto en extreme RSI).

---

## ADR-014: No usar PPP (Purchasing Power Parity)

### Decisión
No incorporar PPP como factor en la estrategia.

### Evidencia
- **Sarno & Taylor (2002, IMF):** PPP funciona con "half-life of 3-5 years."
- **BBVA Research (2025):** EUR/USD forecasts solo superan random walk "from the nine-month ahead forecast period."
- Nuestro timeframe es 1-5 días. PPP es irrelevante en este horizonte.

---

## ADR-015: No usar fundamentales como señal a corto plazo (<1 semana)

### Decisión
Los macro fundamentales informan el **sesgo direccional** (compra o venta), pero no el **timing** de entrada.

### Evidencia
- **Meese-Rogoff puzzle (1983):** Los modelos macroeconómicos no superan al random walk en predicción a corto plazo. Este resultado ha resistido 40+ años de investigación.
- **Rossi (2013):** Predictabilidad depende del horizonte. A corto plazo, técnicos > fundamentales.
- **ECB (2023):** Policy divergence + communication tone tiene poder predictivo, pero a horizonte mensual+.

### Implementación
- Fundamentales definen la **dirección** del composite signal (peso: 35%).
- Técnicos definen el **timing** de entrada (cuándo exactamente entrar).
- Nunca entramos basándonos solo en fundamentales sin confirmación técnica.

---

## ADR-016: Debate bull/bear (1 round) sobre múltiples rounds

### Decisión
1 round de debate por defecto (configurable).

### Justificación
1. **TradingAgents default:** `max_debate_rounds: 1`
2. **Coste:** Cada round adicional = 2 llamadas LLM extra (~$0.01-0.10 dependiendo del modelo).
3. **Diminishing returns:** El primer round captura las divergencias principales. Rounds adicionales tienden a ser repetitivos.
4. **Latencia:** Cada round añade ~5-10s al ciclo de análisis.

### Cuándo aumentar a 2+ rounds
- Si observamos que el judge frecuentemente reporta "insufficient debate depth."
- Para señales con alta ambigüedad (confianza determinista entre 0.45-0.55).
- A/B testing en paper trading.

---

## ADR-017: FinBERT local sobre Alpha Vantage sentiment API

### Decisión
Ejecutar FinBERT (ProsusAI/finbert) localmente para scoring de sentimiento de noticias.

### Justificación
| Criterio | FinBERT local | Alpha Vantage NEWS_SENTIMENT |
|---|---|---|
| Coste | Gratis (modelo local) | 25 requests/día free, $49/mo paid |
| Rate limit | Sin límite | 25/día (free) |
| Latencia | ~100ms/artículo (CPU) | ~200ms (API call) |
| Calidad | Entrenado en datos financieros | Propietario, no documentado |
| Offline | ✅ | ❌ |
| GPU necesaria | No (CPU es suficiente para <20 artículos/ciclo) | N/A |

### Alternativa futura
Si la calidad del scoring no es suficiente, evaluar:
- Fine-tuning de FinBERT con datos forex específicos
- Alpha Vantage como backup ($49/mo)
- Massive.com Benzinga partnership (incluido en $49/mo)

---

---

## ADR-018: Donchian Channel sobre MACD como señal primaria (v3)

### Decisión
Donchian Channel(20) breakout reemplaza MACD(12,26,9) como señal de entrada primaria para Strategy A. MACD se convierte en feature del modelo de meta-labeling en 1H.

### Justificación

| Criterio | MACD(12,26,9) | Donchian(20) |
|---|---|---|
| Parámetros | 3 (más riesgo de overfitting) | 1 (robusto) |
| Tipo | Lagging (basado en EMAs) | Structural (breakout de rango real) |
| Captura de colas | Pierde el inicio (señal llega tarde) | Captura desde la ruptura |
| Track record | 606K trades: "lagging, limited standalone" | Turtle Traders: $175M+; Hurst/Ooi/Pedersen: 100 años |
| Falsos positivos en trending | Moderados (whipsaws en momentum débil) | Bajos (breakout limpio) |

### Alternativa descartada
Mantener MACD como primaria: la segunda evaluación extrema demostró que 12 condiciones de entrada (incluyendo MACD cross + RSI + EMA + etc.) producen P(all correct) = 0.85^12 = 14.2%. Simplificar a 4 condiciones con Donchian como primaria resuelve este problema.

---

## ADR-019: ADX+DI+BB Width como detector de régimen primario (v3)

### Decisión
ADX(14) + DI+/DI- + BB Width percentile reemplaza HMM como detector de régimen primario. HMM se convierte en confirmación secundaria usando Online HMM (Cappe 2009).

### Justificación
1. **HMM batch tiene look-ahead bias** — Entrenar en toda la serie histórica "ve" distribuciones futuras
2. **HMM tiene false positive rate no cuantificado** — Sharpe OOS de 0.11-0.71 (rango enorme)
3. **HMM tiene lag de 1-5 días** — La naturaleza latente del modelo introduce retraso
4. **ADX+DI es determinista** — Mismos inputs siempre producen mismo output, sin entrenamiento, sin bias

### Alternativa descartada
Mantener HMM como primario: El Online HMM (Cappe 2009) resuelve el look-ahead bias pero no el lag ni el false positive rate desconocido. Mejor como secondary confirmation.

---

## ADR-020: Clasificación LLM sobre debate bull/bear (v3)

### Decisión
Eliminar el patrón de debate (bull → bear → judge) y reemplazar con clasificación estructurada (FOMC-RoBERTa local + self-consistency).

### Justificación
1. **No hay evidencia de que el debate LLM mejore decisiones de trading** — StockBench (2025): "Most LLM agents struggle to outperform buy-and-hold"
2. **Coste excesivo** — 4-6 API calls por ciclo vs 1-2 en clasificación
3. **Latencia** — 10-30s (debate) vs 1-5s (clasificación local + API puntual)
4. **El edge real del LLM es NLP** — Clasificar hawkish/dovish tiene 80%+ accuracy (BIS WP 1215). Debatir números no.

### Alternativa descartada
Debate con 1 round (ADR-016): Aunque más barato que múltiples rounds, sigue siendo más caro y lento que clasificación directa, sin evidencia de mejora.

---

## ADR-021: CPPI graduated sobre binary weekly stop (v3)

### Decisión
Reemplazar "si drawdown > 5% semanal → stop ALL" con CPPI graduated deleveraging (25% a 3%, 50% a 5%, 75% a 10%, halt a 15%).

### Justificación
1. **Binary stop causa "cliff effect"** — Un día malo te saca del mercado toda la semana, perdiendo potenciales recuperaciones
2. **CPPI es estándar institucional** — Black & Perold 1992, usado por ~70% de structured products en Europa
3. **Graduado permite participar en recuperación** — A 7% drawdown, en vez de 0% exposure, tienes 50%

### Alternativa descartada
Weekly binary stop (v2): Demasiado agresivo, pierde señales buenas durante la pausa.

---

## ADR-022: Dukascopy + ALFRED sobre OANDA + FRED para backtesting (v3)

### Decisión
Dukascopy para price data y ALFRED para macro data en backtesting. OANDA se mantiene solo para ejecución live.

### Justificación
1. **Dukascopy tiene tick data de mayor calidad** — Usado por investigadores académicos, sin gaps significativos
2. **ALFRED proporciona data vintages** — Qué dato estaba disponible en cada fecha, no el dato revisado. GDP se revisa 3+ veces en 2 años. FRED da el valor final, no el que existía cuando el sistema habría tomado la decisión. Esto es look-ahead bias.

### Alternativa descartada
OANDA + FRED (v2): Adecuado para live trading pero introduce biases en backtesting.

---

## ADR-023: BM25 + FAISS hybrid memory sobre BM25-only (v3)

### Decisión
Mantener BM25 para memorias de texto (reflections, lessons) y añadir Fin-E5 + FAISS para búsqueda de patrones históricos similares.

### Justificación
1. **BM25 sigue siendo mejor para datos financieros term-heavy** — "FOMC rate hold", "NFP miss" son matches lexicales
2. **FAISS añade búsqueda semántica** — "Has this EXACT pattern happened before?" requiere similarity semántica, no lexical
3. **Complementarios, no sustitutos** — BM25 para memoria de agentes, FAISS para Strategy C (event similarity)

### Alternativa descartada
BM25-only (ADR-008): Insuficiente para pattern matching semántico que necesita Strategy C.
FAISS-only: Perdería la precision de matches exactos que BM25 excels en.

---

## Resumen de decisiones

| # | Decisión | Alternativa principal descartada | Razón clave |
|---|---|---|---|
| 001 | Swing trading | Intraday | LLMs necesitan 30-45s; swing da tiempo suficiente |
| 002 | EUR/USD solo | Multi-pair | MACD solo es profitable en EUR/USD, no en otros pares |
| 003 | Híbrido (determinista + LLM) | LLM-only | LLMs alucinan números; code no |
| 004 | LangGraph | CrewAI | Audit trail nativo, probado en trading (TradingAgents) |
| 005 | OANDA + FRED/ECB | Massive-only | OANDA es broker; FRED/ECB son gratis |
| 006 | PostgreSQL | TimescaleDB | <100K filas; TimescaleDB es overkill |
| 007 | ~~HMM 2-estados primario~~ → **ADX+DI primario (v3)** | ADX-only | **v3:** ADX es determinista, sin look-ahead bias; HMM es secondary |
| 008 | ~~BM25 solo~~ → **BM25 + FAISS hybrid (v3)** | Vector DB solo | **v3:** BM25 para text, FAISS para pattern similarity |
| 009 | ~~MACD+RSI primario~~ → **Donchian(20) primario (v3)** | Indicadores individuales | **v3:** 1 parámetro, structural breakout, 100 años de evidencia |
| 010 | COT como filtro | COT como señal | Lag 3 días, solo predictivo en extremos |
| 011 | Retail sentiment informativo | Retail como señal | No evidencia de poder predictivo causal |
| 012 | No tick volume | Tick volume como señal | Broker-dependent, no correlacionado con volumen real |
| 013 | DXY solo extremos | DXY como leading indicator | Tautológico (EUR = 57.6% de DXY) |
| 014 | No PPP | PPP como factor | Horizonte 3-5 años, irrelevante para swing |
| 015 | Fundamentales = dirección, no timing | Fundamentales para entry | Meese-Rogoff: macro no predice a corto plazo |
| 016 | ~~1 round debate~~ → **No debate, clasificación (v3)** | Múltiples rounds | **v3:** Sin evidencia de que debate mejore trading; clasificación es más barata y rápida |
| 017 | FinBERT local | Alpha Vantage API | Gratis, sin rate limit, offline, calidad comparable |
| **018** | **Donchian Channel primario** | MACD primario | 1 parámetro, captura colas, 100 años de evidencia |
| **019** | **ADX+DI+BB Width primario** | HMM primario | Determinista, sin look-ahead, sin lag significativo |
| **020** | **Clasificación LLM** | Debate bull/bear | Sin evidencia de debate → mejor trading; 90% menos coste |
| **021** | **CPPI graduated** | Binary weekly stop | Evita cliff effect, permite participar en recuperación |
| **022** | **Dukascopy + ALFRED (backtest)** | OANDA + FRED | Mayor calidad, sin revision bias ni look-ahead |
| **023** | **BM25 + FAISS hybrid** | BM25 solo | FAISS para pattern similarity, BM25 para text memory |
