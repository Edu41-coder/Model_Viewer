// Etapa 11 (D-30): cuentas satélite y riesgo externo de la hoja ampliada (Macronia), sección 1
// con tipo de cambio flexible. Balanza de pagos, deuda externa y reservas, cuentas fiscales y
// del banco central, valor en riesgo (VaR) y probabilidad de los shocks de cada escenario.
// Las cifras salen de engine/accounts.js (= engine/model/accounts.py).
import { makeAccountsParams, riskMetrics, scenarioAccounts } from "../../engine/accounts.js";
import { solve } from "../../engine/model.js";
import { makeShocks } from "../../engine/params.js";
import { escapeHtml, fmtNum } from "../format.js";
import { AXIS, baseLayout, draw } from "../plot.js";
import { SCENARIO_STYLES } from "../store.js";

const CAT = ["#257de0", "#f47230", "#00b894", "#f2a600", "#ee7fac", "#6a4ce2", "#7a828c"];
const flex = (p, s) => solve(p, s, "flexible");
const title = (text) => ({ text, font: { size: 14 }, x: 0.01 });

function onlyFlexible(el, mode) {
  if (mode === "flexible") return false;
  window.Plotly.purge(el);
  el.innerHTML = `<p class="muted" style="margin:1rem">Las cuentas satélite de la hoja ampliada (D-30) se
    calculan con tipo de cambio <b>flexible</b> (modo A de la hoja). Cambia el modo del panel a «Flexible».</p>`;
  return true;
}

/** Cuentas de los escenarios activos (null en los que tienen error). */
function compute(sol, state) {
  const A = makeAccountsParams(state.accounts);
  const ok = sol.list.filter((s) => !s.error);
  const shocks = ok.map((s) => makeShocks(s.shocks));
  const acc = scenarioAccounts(sol.p, shocks, ok.map((s) => s.res), A, flex);
  return { A, rows: ok.map((s, i) => ({ sc: s, a: acc[i] })) };
}

/** Unidades de la balanza de pagos: % del PIB en USD, o USD con la escala de Y^P / S₋₁. */
function usdConv(units) {
  if (units.flows === "money") {
    const cur = /millones/i.test(units.currency) ? "millones de USD" : "USD (escala Y^P/S)";
    return { money: true, axis: cur, suffix: ` ${cur}`, f: (v) => v };
  }
  return { money: false, axis: "% del PIB en USD", suffix: " % del PIB", f: (v) => v * 100 };
}

function scenarioHead(rows, first) {
  return `<tr><th>${first}</th>${rows.map(({ sc }) => `<th><span class="swatch-inline" style="border-top-color:${
    SCENARIO_STYLES[sc.k].color};border-top-style:${sc.k === 0 ? "solid" : "dashed"}"></span>${escapeHtml(sc.name)}</th>`).join("")}</tr>`;
}

function table(el, head, groups, note) {
  window.Plotly.purge(el);
  const body = groups.map(([g, lines]) => `<tr><th colspan="99" style="text-align:left;padding-top:.5rem">${g}</th></tr>` +
    lines.map(([lab, vals]) => `<tr><td>${lab}</td>${vals.map((v) => `<td>${v}</td>`).join("")}</tr>`).join("")).join("");
  el.innerHTML = `<table class="data acc"><thead>${head}</thead><tbody>${body}</tbody></table>
    <p class="muted" style="margin:.3rem .6rem;font-size:.78rem">${note}</p>`;
}

const pct = (v, d = 2) => `${fmtNum(v * 100, d)} %`;

// ------------------------------------------------------------------ balanza de pagos

export function chartBop(el, sol, mode, units, state) {
  if (onlyFlexible(el, mode)) return;
  const { rows } = compute(sol, state);
  const uc = usdConv(units);
  const items = [
    ["Comercio", "Balanza comercial", (a) => a.bop.trade_balance],
    ["Intereses", "Intereses de la deuda externa", (a) => a.bop.interest],
    ["Transf.", "Transferencias corrientes", (a) => a.bop.transfers],
    ["<b>CC</b>", "Cuenta corriente", (a) => a.bop.current_account],
    ["IED", "Inversión extranjera directa", (a) => a.bop.fdi],
    ["Cartera", "Cartera (acciones)", (a) => a.bop.equity],
    ["Deuda<br>pública", "Deuda pública (bonos y préstamos)", (a) => a.bop.bonds_public + a.bop.loans_public],
    ["Corto<br>plazo", "Corto plazo y otros (residuo)", (a) => a.bop.short_term],
    ["Δ<br>reservas", "Variación de reservas (+ = acumulación)", (a) => a.bop.reserves_change],
  ];
  const x = items.map(([l]) => l);
  const traces = rows.map(({ sc, a }) => ({
    type: "bar", name: sc.name, x, customdata: items.map(([, full]) => full),
    y: items.map(([, , f]) => uc.f(uc.money ? f(a) : f(a) / a.debt.gdp_usd)),
    marker: { color: SCENARIO_STYLES[sc.k].color, line: { color: "#ffffff", width: 1 } },
    hovertemplate: `${escapeHtml(sc.name)}<br>%{customdata}: %{y:,.3f}${uc.suffix}<extra></extra>`,
  }));
  draw(el, traces, baseLayout({
    title: title("Balanza de pagos en USD (hoja ampliada, External Sector Dashboard)"),
    barmode: "group", bargap: 0.25, bargroupgap: 0.08, barcornerradius: 4,
    shapes: [{ type: "line", xref: "x", yref: "paper", x0: 3.5, x1: 3.5, y0: 0, y1: 1,
      line: { color: "#c9cdd3", width: 1, dash: "dot" } }],
    annotations: [
      { xref: "x", yref: "paper", x: 1.5, y: 1, yanchor: "bottom", showarrow: false, text: "Cuenta corriente", font: { size: 11, color: "#5f6368" } },
      { xref: "x", yref: "paper", x: 6, y: 1, yanchor: "bottom", showarrow: false, text: "Cuenta financiera y reservas", font: { size: 11, color: "#5f6368" } },
    ],
    xaxis: { ...AXIS, tickangle: 0 },
    yaxis: { ...AXIS, title: { ...AXIS.title, text: uc.axis }, zeroline: true },
    margin: { l: 60, r: 24, t: 52, b: 78 },
  }));
}

// ------------------------------------------------------------------ deuda externa y reservas

export function chartExtDebt(el, sol, mode, units, state) {
  if (onlyFlexible(el, mode)) return;
  const { rows, A } = compute(sol, state);
  const v = (f, d = 2) => rows.map(({ a }) => f(a, d));
  table(el, scenarioHead(rows, "Indicador (tipo flexible)"), [
    ["Tipo de cambio y tasas", [
      ["Tipo de cambio nominal S (moneda / USD)", v((a) => fmtNum(a.S, 4))],
      ["Inflación externa", v((a) => pct(a.pext))],
      ["Tasa de la deuda externa en USD", v((a) => pct(a.i_usd))],
    ]],
    ["Deuda externa", [
      ["Deuda externa / PIB", v((a) => pct(a.debt.ext_debt_gdp, 1))],
      ["Deuda externa inicial / PIB anterior", v(() => pct(A.ext_debt_prev, 1))],
      ["Cuenta corriente primaria / PIB", v((a) => pct(a.debt.primary_ca_gdp))],
      ["Cuenta corriente primaria que estabiliza la deuda / PIB", v((a) => pct(a.debt.ds_primary_ca))],
      ["Brecha (estabilizadora − actual)", v((a) => pct(a.debt.pca_gap))],
      ["Posición de inversión internacional / PIB", v((a) => pct(a.debt.niip_gdp, 1))],
    ]],
    ["Suficiencia de reservas", [
      ["Reservas (USD)", v((a) => fmtNum(a.reserves.usd, 2))],
      ["Reservas / amortización de la deuda (años)", v((a) => fmtNum(a.reserves.years_of_amortization, 2))],
      ["Reservas / deuda a corto plazo", v((a) => fmtNum(a.reserves.to_short_term_debt, 2))],
      ["Reservas en meses de importaciones", v((a) => fmtNum(a.reserves.months_of_imports, 2))],
      ["Reservas / M2", v((a) => pct(a.cb.reserves_m2, 1))],
    ]],
  ], `Niveles en USD con la escala Y^P / S₋₁ (S₋₁ = ${fmtNum(A.S_prev, 2)}). Reglas habituales: reservas ≥ 3 meses
    de importaciones y ≥ 100 % de la deuda a corto plazo (Greenspan-Guidotti). La hoja calcula los «meses» con las
    exportaciones; aquí se usan las importaciones (D-30).`);
}

// ------------------------------------------------------------------ fiscal y banco central

export function chartFiscalCb(el, sol, mode, units, state) {
  if (onlyFlexible(el, mode)) return;
  const { rows } = compute(sol, state);
  const v = (f) => rows.map(({ a }) => f(a));
  const lv = (x) => fmtNum(x, 2);
  table(el, scenarioHead(rows, "Cuenta (tipo flexible)"), [
    ["Cuentas fiscales (% del PIB nominal)", [
      ["Ingresos", v((a) => pct(a.fiscal_pct.revenue))],
      ["Gasto primario", v((a) => pct(a.fiscal_pct.expenditure))],
      ["Saldo primario", v((a) => pct(a.fiscal_pct.primary_balance))],
      ["Intereses", v((a) => pct(a.fiscal_pct.interest))],
      ["Saldo global", v((a) => pct(a.fiscal_pct.overall_balance))],
      ["Tasa de interés nominal de la deuda (r + π + spread)", v((a) => pct(a.fiscal.rate))],
      ["Deuda pública", v((a) => pct(a.fiscal_pct.debt, 1))],
      ["Financiamiento interno", v((a) => pct(a.fiscal_pct.fin_domestic))],
      ["… del que banco central", v((a) => pct(a.fiscal_pct.fin_cb))],
      ["Financiamiento externo", v((a) => pct(a.fiscal_pct.fin_external))],
    ]],
    [`Banco central (${escapeHtml(units.currency)})`, [
      ["Base monetaria", v((a) => lv(a.cb.base_money))],
      ["  Efectivo", v((a) => lv(a.cb.currency))],
      ["  Depósitos y otros", v((a) => lv(a.cb.deposits))],
      ["Reservas internacionales netas", v((a) => lv(a.cb.nir))],
      ["Crédito neto al gobierno", v((a) => lv(a.cb.credit_gov))],
      ["Otros activos internos netos (residuo)", v((a) => lv(a.cb.other_domestic))],
      ["Esterilización (Δ otros activos frente al escenario sin shocks)", v((a) => lv(a.cb.sterilization ?? 0))],
      ["Nivel de precios (base 100)", v((a) => fmtNum(a.price_level, 2))],
    ]],
  ], `Modo A de la hoja «Fiscal and CB Dashboard»: la deuda acumula el déficit con la regla de medio periodo y la base
    monetaria sigue a la demanda de dinero (π, gap, i). Esterilización > 0: el banco central compensa con crédito interno
    una pérdida de reservas. Valores en el nivel de precios del periodo.`);
}

// ------------------------------------------------------------------ riesgo externo (VaR)

export function chartRisk(el, sol, mode, units, state) {
  if (onlyFlexible(el, mode)) return;
  const A = makeAccountsParams(state.accounts);
  const base = sol.list.find((s) => !s.error);
  const rm = riskMetrics(sol.p, base.res, A, flex);
  const lv = ["1", "5", "10"];
  const x = lv.map((k) => `VaR ${k} %`);
  const dw = rm.double_whammy;
  const series = [
    [`efp (σ = ${fmtNum(A.var_sd_efp * 100, 1)} %)`, lv.map((k) => rm.efp[`gap_${k}`])],
    [`ln TT (σ = ${fmtNum(A.var_sd_tt * 100, 1)} %)${A.var_corr ? ", con efp correlacionado" : ""}`, lv.map((k) => rm.tt[`gap_${k}`])],
    [`Doble golpe TT + efp, ρ = ${fmtNum(dw[1].corr, 2)}`, lv.map((k) => dw[1][`gap_${k}`])],
    [`Doble golpe TT + efp, ρ = ${fmtNum(dw[2].corr, 2)}`, lv.map((k) => dw[2][`gap_${k}`])],
  ];
  const traces = series.map(([name, y], j) => ({
    type: "bar", name, x, y: y.map((g) => g * 100),
    marker: { color: CAT[j], line: { color: "#ffffff", width: 1 } },
    hovertemplate: `${escapeHtml(name)}<br>%{x}: gap %{y:.2f} %<extra></extra>`,
  }));
  draw(el, traces, baseLayout({
    title: title(`Valor en riesgo: caída del gap ante shocks externos extremos (${escapeHtml(base.name)})<br>` +
      `<span style="font-size:11px;color:#5f6368">∂gap/∂efp = ${fmtNum(rm.d_gap_d_efp, 3)} · ∂gap/∂ln TT = ${fmtNum(rm.d_gap_d_tt, 3)}</span>`),
    barmode: "group", bargap: 0.3, bargroupgap: 0.08, barcornerradius: 4,
    yaxis: { ...AXIS, title: { ...AXIS.title, text: "Impacto en el gap (% de Y^P)" }, ticksuffix: " %", zeroline: true },
    margin: { l: 60, r: 24, t: 56, b: 78 },
  }));
}

export function chartRiskProb(el, sol, mode, units, state) {
  if (onlyFlexible(el, mode)) return;
  const A = makeAccountsParams(state.accounts);
  const rows = sol.list.filter((s) => !s.error).map((sc) => ({ sc, rm: riskMetrics(sol.p, sc.res, A, flex) }));
  const v = (f) => rows.map(({ rm }) => f(rm));
  table(el, scenarioHead(rows, "Shock externo del escenario"), [
    ["Presiones financieras externas (efp)", [
      ["efp del equilibrio (incluye el inducido por ka)", v((r) => pct(r.efp.value))],
      ["Media de efp condicionada a TT", v((r) => pct(r.efp.mean))],
      ["Probabilidad de un efp igual o mayor", v((r) => pct(r.efp.prob, 1))],
    ]],
    ["Términos de intercambio", [
      ["ln TT del escenario", v((r) => pct(r.tt.value))],
      ["Probabilidad de un ln TT igual o menor", v((r) => pct(r.tt.prob, 1))],
    ]],
    ["Conjunta", [["Probabilidad de ambos (independencia)", v((r) => pct(r.joint_prob, 1))]]],
  ], `Distribuciones normales de la hoja «Streamlined Dashboard» (σ_efp = ${fmtNum(A.var_sd_efp * 100, 1)} %,
    σ_TT = ${fmtNum(A.var_sd_tt * 100, 1)} %, ρ = ${fmtNum(A.var_corr, 2)}). Un escenario sin shocks tiene probabilidad 50 %
    en cada cola. La hoja calcula además un «VaR conjunto» como producto de cuantiles, que no se reproduce (D-30).`);
}
