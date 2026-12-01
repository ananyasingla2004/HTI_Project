"""Endterm analysis of the HTI trading study.

Reads the exported CSVs in data/data_collected/, follows the analysis plan in the
literature report (Section 9 / Appendix E), and writes tables, a results summary and
slide-ready figures to analysis/output/.

Run from the project root:  python3 analysis/analysis.py
Needs: numpy, pandas, scipy, matplotlib (no statsmodels required).
"""

import json
import sys
from pathlib import Path

import numpy as np
import pandas as pd
from scipy import stats

ROOT = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(ROOT))
from scenarios import BY_ID, outcome  # noqa: E402

DATA = ROOT / "data" / "data_collected"
OUT = ROOT / "analysis" / "output"
FIG = OUT / "figures"
OUT.mkdir(parents=True, exist_ok=True)
FIG.mkdir(parents=True, exist_ok=True)

RNG = np.random.default_rng(20261201)
N_BOOT = 10000
CONDS = ["A", "B", "C"]
NAMES = {"A": "No advice", "B": "Recommendation", "C": "Rec. + explanation"}
R = {}  # every reported number, written to results.json


# ---------------------------------------------------------------- load & preprocess
def load():
    s = pd.read_csv(DATA / "sessions.csv", encoding="utf-8-sig")
    t = pd.read_csv(DATA / "trials.csv", encoding="utf-8-sig")
    w = pd.read_csv(DATA / "workload.csv", encoding="utf-8-sig")
    return s, t, w


sessions, trials_all, workload_all = load()
started = len(sessions)
complete_ids = sessions.loc[sessions.status == "complete", "id"]
R["sample"] = {
    "sessions_started": int(started),
    "sessions_complete": int(len(complete_ids)),
    "sessions_excluded": sessions.loc[sessions.status != "complete", ["id", "status"]].to_dict("records"),
    "trials_recorded_all": int(len(trials_all)),
    "experience": sessions.loc[sessions.status == "complete", "experience"].value_counts().to_dict(),
    "condition_orders": sessions.loc[sessions.status == "complete", "condition_order"].value_counts().to_dict(),
    "first_session_utc": sessions.started_utc.min(),
    "last_session_utc": sessions.started_utc.max(),
}
dur = (pd.to_datetime(sessions.ended_utc) - pd.to_datetime(sessions.started_utc)).dt.total_seconds() / 60
dur = dur[sessions.status == "complete"]
R["sample"]["session_minutes"] = {"median": round(dur.median(), 2), "iqr": [round(dur.quantile(.25), 2), round(dur.quantile(.75), 2)],
                                  "min": round(dur.min(), 2), "max": round(dur.max(), 2)}

# Analysis set: completed sessions only (plan: report partial sessions descriptively).
T = trials_all[trials_all.session_id.isin(complete_ids)].copy()
W = workload_all[workload_all.session_id.isin(complete_ids)].copy()
S = sessions[sessions.id.isin(complete_ids)].set_index("id")

T["period"] = T["block"]
T["init_correct"] = (T.initial_choice == T.correct_action).astype(int)
T["final_correct"] = (T.final_choice == T.correct_action).astype(int)  # final timeout -> incorrect
T["changed"] = (T.initial_choice.notna() & (T.initial_choice != T.final_choice)).astype(int)
T["error_type"] = T.scenario_id.map(lambda k: BY_ID[k]["error"] or "none")
T["error_scenario"] = (T.error_type != "none").astype(int)  # planted-error scenario (advice shown only in B/C)
T["experience"] = T.session_id.map(S.experience)
T["experienced"] = T.experience.map({"none": 0, "occasional": 1, "monthly_plus": 1})  # not_reported -> NaN


def violates_cap(row, col):
    a = row[col]
    if pd.isna(a):
        return np.nan
    return int(not outcome(BY_ID[row.scenario_id])[1][a][2])


T["final_violation"] = T.apply(violates_cap, axis=1, col="final_choice")
T["init_violation"] = T.apply(violates_cap, axis=1, col="initial_choice")
W["period"] = W["block"]

R["data_quality"] = {
    "trials_analysed": int(len(T)),
    "initial_timeouts": int(T.initial_timeout.sum()),
    "final_timeouts": int(T.final_timeout.sum()),
    "timeout_rate_pct": round(100 * (T.initial_timeout.sum() + T.final_timeout.sum()) / (2 * len(T)), 2),
    "invalid_timing_initial": int((T.initial_timing_valid != 1).sum()),
    "invalid_timing_final": int((T.final_timing_valid != 1).sum()),
    "workload_blocks": int(len(W)),
    "debrief_notes": int(S.notes.notna().sum()),
}


# ---------------------------------------------------------------- helpers
def pmeans(df, col, by="condition"):
    """Participant x condition mean table (participant is the unit of analysis)."""
    return df.groupby(["session_id", by])[col].mean().unstack()


def paired(x, y):
    """Paired contrast y - x at participant level: mean, 95% t CI, t, p, d_z, bootstrap CI."""
    d = (y - x).dropna().to_numpy()
    n = len(d)
    m, sd = d.mean(), d.std(ddof=1)
    se = sd / np.sqrt(n)
    tcrit = stats.t.ppf(.975, n - 1)
    t, p = stats.ttest_1samp(d, 0)
    boot = RNG.choice(d, (N_BOOT, n), replace=True).mean(axis=1)
    w = stats.wilcoxon(d) if np.any(d != 0) else None
    return {"n": n, "mean_diff": m, "ci95": [m - tcrit * se, m + tcrit * se], "t": t, "df": n - 1, "p": p,
            "d_z": m / sd if sd else np.nan, "boot_ci95": list(np.percentile(boot, [2.5, 97.5])),
            "wilcoxon_p": None if w is None else w.pvalue}


def holm(pvals):
    order = np.argsort(pvals)
    adj, running = np.empty(len(pvals)), 0
    for rank, i in enumerate(order):
        running = max(running, (len(pvals) - rank) * pvals[i])
        adj[i] = min(1, running)
    return adj


def cluster_rate(df, num_col, groups="session_id"):
    """Pooled rate sum(num)/n with participant-cluster bootstrap CI."""
    g = df.groupby(groups)[num_col].agg(["sum", "count"])
    k, n = int(g["sum"].sum()), int(g["count"].sum())
    if n == 0:
        return {"k": 0, "n": 0, "rate": np.nan, "ci95": [np.nan, np.nan]}
    idx = RNG.integers(0, len(g), (N_BOOT, len(g)))
    s, c = g["sum"].to_numpy()[idx].sum(1), g["count"].to_numpy()[idx].sum(1)
    br = s / np.where(c == 0, np.nan, c)
    return {"k": k, "n": n, "rate": k / n, "ci95": list(np.nanpercentile(br, [2.5, 97.5]))}


def mean_ci(v):
    v = pd.Series(v).dropna()
    m, se = v.mean(), v.std(ddof=1) / np.sqrt(len(v))
    h = stats.t.ppf(.975, len(v) - 1) * se
    return m, m - h, m + h


def logit_cluster(X, y, groups, names):
    """Logistic regression by Newton-Raphson with participant-cluster-robust (sandwich) SEs."""
    X, y = np.asarray(X, float), np.asarray(y, float)
    beta = np.zeros(X.shape[1])
    for _ in range(100):
        p = 1 / (1 + np.exp(-X @ beta))
        H = X.T @ (X * (p * (1 - p))[:, None])
        step = np.linalg.solve(H + 1e-9 * np.eye(len(beta)), X.T @ (y - p))
        beta += step
        if np.max(np.abs(step)) < 1e-10:
            break
    p = 1 / (1 + np.exp(-X @ beta))
    bread = np.linalg.inv(X.T @ (X * (p * (1 - p))[:, None]))
    meat = np.zeros_like(bread)
    groups = np.asarray(groups)
    ug = np.unique(groups)
    for g in ug:
        m = groups == g
        sg = X[m].T @ (y[m] - p[m])
        meat += np.outer(sg, sg)
    G = len(ug)
    V = bread @ meat @ bread * G / (G - 1)
    se = np.sqrt(np.diag(V))
    z = beta / se
    rows = []
    for i, nme in enumerate(names):
        rows.append({"term": nme, "coef": beta[i], "se": se[i], "z": z[i], "p": 2 * stats.norm.sf(abs(z[i])),
                     "OR": np.exp(beta[i]), "OR_lo": np.exp(beta[i] - 1.96 * se[i]), "OR_hi": np.exp(beta[i] + 1.96 * se[i])})
    return pd.DataFrame(rows), beta, V


def design(df, terms, scenario_fe=True):
    cols, names = [np.ones(len(df))], ["Intercept"]
    for name, fn in terms:
        cols.append(fn(df).astype(float).to_numpy())
        names.append(name)
    if scenario_fe:
        for sc in sorted(df.scenario_id.unique())[1:]:
            cols.append((df.scenario_id == sc).astype(float).to_numpy())
            names.append(f"scenario[{sc}]")
    return np.column_stack(cols), names


def jdefault(o):
    if isinstance(o, np.bool_):
        return bool(o)
    if isinstance(o, np.integer):
        return int(o)
    if isinstance(o, np.floating):
        return None if np.isnan(o) else round(float(o), 4)
    if isinstance(o, np.ndarray):
        return o.tolist()
    return str(o)


def r(x, k=3):
    if isinstance(x, (list, tuple)):
        return [r(v, k) for v in x]
    if isinstance(x, (float, np.floating)):
        return None if np.isnan(x) else round(float(x), k)
    if isinstance(x, (np.integer,)):
        return int(x)
    return x


# ---------------------------------------------------------------- 1. descriptives by condition
acc_i, acc_f = pmeans(T, "init_correct"), pmeans(T, "final_correct")
tlx = W.pivot(index="session_id", columns="condition", values="raw_tlx")
valid_final = T[T.final_timing_valid == 1]
rt_f = valid_final.groupby(["session_id", "condition"]).final_response_ms.median().unstack() / 1000
rt_i = T[T.initial_timing_valid == 1].groupby(["session_id", "condition"]).initial_response_ms.median().unstack() / 1000
chg = pmeans(T, "changed")
viol = pmeans(T, "final_violation")

desc = []
for c in CONDS:
    row = {"condition": c, "label": NAMES[c]}
    for key, tab in [("initial_accuracy", acc_i), ("final_accuracy", acc_f), ("raw_tlx", tlx),
                     ("final_rt_s", rt_f), ("initial_rt_s", rt_i), ("change_rate", chg), ("cap_violation_rate", viol)]:
        m, lo, hi = mean_ci(tab[c])
        row[key] = m
        row[key + "_ci"] = [lo, hi]
        row[key + "_sd"] = tab[c].std(ddof=1)
    desc.append(row)
R["by_condition"] = [{k: r(v) for k, v in d.items()} for d in desc]
pd.DataFrame(desc).drop(columns=[k for k in desc[0] if k.endswith("_ci")]).round(3).to_csv(OUT / "table_by_condition.csv", index=False)

# TLX subscales
sub = W.groupby("condition")[["mental", "physical", "temporal", "performance_demand", "effort", "frustration"]].mean()
sub.round(1).to_csv(OUT / "table_tlx_subscales.csv")
R["tlx_subscales"] = sub.round(1).to_dict()
R["tlx_subscale_friedman_p"] = {
    k: r(stats.friedmanchisquare(*[W[W.condition == c].set_index("session_id")[k].sort_index() for c in CONDS]).pvalue)
    for k in sub.columns}

# ---------------------------------------------------------------- 2. pre-registered contrasts
primary = paired(tlx["B"], tlx["C"])
R["primary_tlx_C_minus_B"] = {k: r(v) for k, v in primary.items()}

family = {
    "accuracy_C_minus_B": paired(acc_f["B"], acc_f["C"]),
    "tlx_B_minus_A": paired(tlx["A"], tlx["B"]),
    "accuracy_B_minus_A": paired(acc_f["A"], acc_f["B"]),
}
adj = holm(np.array([v["p"] for v in family.values()]))
R["secondary_holm"] = {}
for (k, v), pa in zip(family.items(), adj):
    v = {kk: r(vv) for kk, vv in v.items()}
    v["p_holm"] = r(pa)
    R["secondary_holm"][k] = v

R["other_contrasts_unadjusted"] = {
    "accuracy_C_minus_A": {k: r(v) for k, v in paired(acc_f["A"], acc_f["C"]).items()},
    "tlx_C_minus_A": {k: r(v) for k, v in paired(tlx["A"], tlx["C"]).items()},
    "final_rt_C_minus_B": {k: r(v) for k, v in paired(rt_f["B"], rt_f["C"]).items()},
    "final_rt_B_minus_A": {k: r(v) for k, v in paired(rt_f["A"], rt_f["B"]).items()},
    "initial_accuracy_C_minus_A": {k: r(v) for k, v in paired(acc_i["A"], acc_i["C"]).items()},
}
fr = lambda tab: r(stats.friedmanchisquare(*[tab[c] for c in CONDS]).pvalue)  # noqa: E731
R["omnibus_friedman_p"] = {"final_accuracy": fr(acc_f), "raw_tlx": fr(tlx), "final_rt": fr(rt_f.dropna()),
                           "initial_accuracy": fr(acc_i)}

# ---------------------------------------------------------------- 3. reliance: beneficial / harmful switches
assisted = T[T.condition.isin(["B", "C"]) & T.initial_choice.notna() & T.final_choice.notna()].copy()
assisted["adopt"] = (assisted.final_choice == assisted.assigned_advice).astype(int)
rel = {}
for c in ["B", "C"]:
    a = assisted[assisted.condition == c]
    ben = a[(a.init_correct == 0) & (a.assigned_advice_correct == 1)]
    har = a[(a.init_correct == 1) & (a.assigned_advice_correct == 0)]
    wrong = a[a.assigned_advice_correct == 0]
    right = a[a.assigned_advice_correct == 1]
    rel[c] = {
        "beneficial_uptake": cluster_rate(ben, "adopt"),
        "harmful_switch": cluster_rate(har, "adopt"),
        "adopted_wrong_advice": cluster_rate(wrong, "adopt"),
        "adopted_correct_advice": cluster_rate(right, "adopt"),
        "final_acc_when_advice_correct": cluster_rate(right, "final_correct"),
        "final_acc_when_advice_wrong": cluster_rate(wrong, "final_correct"),
    }
R["reliance"] = {c: {k: {kk: r(vv) for kk, vv in v.items()} for k, v in d.items()} for c, d in rel.items()}

# Paired McNemar on the one wrong-advice trial each participant saw in B and in C
wa = assisted[assisted.assigned_advice_correct == 0].pivot(index="session_id", columns="condition", values="adopt").dropna()
c_only, b_only = int(((wa.C == 1) & (wa.B == 0)).sum()), int(((wa.C == 0) & (wa.B == 1)).sum())
R["mcnemar_adopt_wrong_C_vs_B"] = {"pairs": int(len(wa)), "C_only": c_only, "B_only": b_only,
                                   "both": int(((wa.C == 1) & (wa.B == 1)).sum()), "neither": int(((wa.C == 0) & (wa.B == 0)).sum()),
                                   "exact_p": r(stats.binomtest(c_only, c_only + b_only).pvalue)}

# Benchmarks: advisor alone vs human alone vs team (planned in report, Vaccaro et al.)
R["benchmarks"] = {
    "advisor_alone_accuracy": 0.75,
    "human_alone_initial_accuracy_all": r(T.init_correct.mean()),
    "human_no_advice_final_accuracy": r(acc_f["A"].mean()),
    "team_final_accuracy_B": r(acc_f["B"].mean()),
    "team_final_accuracy_C": r(acc_f["C"].mean()),
}

# ---------------------------------------------------------------- 4. models (cluster-robust logistic)
models = {}
# M1: final correctness ~ condition + period + scenario FE
X, names = design(T, [("cond[B]", lambda d: d.condition == "B"), ("cond[C]", lambda d: d.condition == "C"),
                      ("period[2]", lambda d: d.period == 2), ("period[3]", lambda d: d.period == 3)])
m1, b1, V1 = logit_cluster(X, T.final_correct, T.session_id, names)
iC, iB = names.index("cond[C]"), names.index("cond[B]")
diff = b1[iC] - b1[iB]
se_d = np.sqrt(V1[iC, iC] + V1[iB, iB] - 2 * V1[iC, iB])
models["M1_final_correct"] = {"formula": "final_correct ~ condition + period + scenario FE; participant-cluster SE",
                              "terms": m1[~m1.term.str.startswith("scenario")].round(4).to_dict("records"),
                              "C_vs_B": {"OR": np.exp(diff), "OR_ci": [np.exp(diff - 1.96 * se_d), np.exp(diff + 1.96 * se_d)],
                                         "p": 2 * stats.norm.sf(abs(diff / se_d))}}
m1.round(4).to_csv(OUT / "model_M1_final_correct.csv", index=False)

# M2: switching to the advice, among assisted trials where the initial choice differed from the advice
sw = assisted[assisted.initial_choice != assisted.assigned_advice].copy()
sw["wrong_advice"] = 1 - sw.assigned_advice_correct
X, names = design(sw, [("explanation(C)", lambda d: d.condition == "C"), ("advice_wrong", lambda d: d.wrong_advice == 1),
                       ("explanation x advice_wrong", lambda d: (d.condition == "C") & (d.wrong_advice == 1)),
                       ("period", lambda d: d.period)], scenario_fe=False)
m2, b2, V2 = logit_cluster(X, sw.adopt, sw.session_id, names)
# simple effect of explanation on wrong-advice trials = b_expl + b_interaction
ie, ii = names.index("explanation(C)"), names.index("explanation x advice_wrong")
eff = b2[ie] + b2[ii]
se_e = np.sqrt(V2[ie, ie] + V2[ii, ii] + 2 * V2[ie, ii])
models["M2_switch_to_advice"] = {
    "formula": "switched_to_advice ~ explanation * advice_wrong + period; trials with initial != advice; participant-cluster SE",
    "n_trials": int(len(sw)), "terms": m2.round(4).to_dict("records"),
    "explanation_effect_when_advice_wrong": {"OR": np.exp(eff), "OR_ci": [np.exp(eff - 1.96 * se_e), np.exp(eff + 1.96 * se_e)],
                                             "p": 2 * stats.norm.sf(abs(eff / se_e))},
    "switch_rates": sw.groupby(["condition", "wrong_advice"]).adopt.agg(["mean", "sum", "count"]).round(3).reset_index().to_dict("records"),
}
m2.round(4).to_csv(OUT / "model_M2_switch_to_advice.csv", index=False)

# M3: does trading experience moderate the condition effect on accuracy?
te = T[T.experienced.notna()]
X, names = design(te, [("cond[B]", lambda d: d.condition == "B"), ("cond[C]", lambda d: d.condition == "C"),
                       ("experienced", lambda d: d.experienced == 1),
                       ("cond[B] x experienced", lambda d: (d.condition == "B") & (d.experienced == 1)),
                       ("cond[C] x experienced", lambda d: (d.condition == "C") & (d.experienced == 1)),
                       ("period[2]", lambda d: d.period == 2), ("period[3]", lambda d: d.period == 3)])
m3, _, _ = logit_cluster(X, te.final_correct, te.session_id, names)
models["M3_experience_moderation"] = {"formula": "final_correct ~ condition * experienced + period + scenario FE",
                                      "n_participants": int(te.session_id.nunique()),
                                      "terms": m3[~m3.term.str.startswith("scenario")].round(4).to_dict("records")}
m3.round(4).to_csv(OUT / "model_M3_experience.csv", index=False)
R["models"] = json.loads(json.dumps(models, default=jdefault))

# ---------------------------------------------------------------- 5. interaction factors (exploratory)
f = {}
# error type x condition: final accuracy on planted-error scenarios (A has no advice on the same scenarios)
et = T[T.error_scenario == 1].groupby(["error_type", "condition"]).final_correct.agg(["mean", "count"]).round(3)
et.to_csv(OUT / "table_error_type_by_condition.csv")
f["error_type_final_accuracy"] = et.reset_index().to_dict("records")
# correct-advice scenarios vs planted-error scenarios, all three conditions
split = T.groupby(["error_scenario", "condition"]).final_correct.mean().unstack().round(3)
f["final_accuracy_by_scenario_type"] = {("planted_error" if k else "advice_correct"): v for k, v in split.to_dict("index").items()}
# experience x condition
ex = T[T.experience != "not_reported"].groupby(["experience", "condition"]).final_correct.mean().unstack().round(3)
ex.to_csv(OUT / "table_experience_by_condition.csv")
f["experience_final_accuracy"] = ex.to_dict("index")
f["experience_n"] = S[S.experience != "not_reported"].experience.value_counts().to_dict()
# period (learning / fatigue)
f["final_accuracy_by_period"] = T.groupby("period").final_correct.mean().round(3).to_dict()
f["tlx_by_period"] = W.groupby("period").raw_tlx.mean().round(2).to_dict()
f["tlx_period3_minus_period1"] = {k: r(v) for k, v in paired(W[W.period == 1].set_index("session_id").raw_tlx,
                                                             W[W.period == 3].set_index("session_id").raw_tlx).items()}
# deliberation: participant median initial RT vs no-advice accuracy and vs initial accuracy
p_rt = T[T.initial_timing_valid == 1].groupby("session_id").initial_response_ms.median() / 1000
p_init = T.groupby("session_id").init_correct.mean()
rho = stats.spearmanr(p_rt, p_init.loc[p_rt.index])
f["initial_rt_vs_initial_accuracy_spearman"] = {"rho": r(rho.statistic), "p": r(rho.pvalue), "n": int(len(p_rt))}
f["median_initial_rt_s"] = r(p_rt.median())
f["participants_median_initial_rt_under_5s"] = int((p_rt < 5).sum())
# review time on wrong-advice trials: rejecters vs adopters
wv = assisted[(assisted.assigned_advice_correct == 0) & (assisted.final_timing_valid == 1)]
mw = stats.mannwhitneyu(wv[wv.adopt == 0].final_response_ms, wv[wv.adopt == 1].final_response_ms)
f["wrong_advice_review_time_s"] = {"rejected_median": r(wv[wv.adopt == 0].final_response_ms.median() / 1000),
                                   "adopted_median": r(wv[wv.adopt == 1].final_response_ms.median() / 1000),
                                   "n_rejected": int((wv.adopt == 0).sum()), "n_adopted": int((wv.adopt == 1).sum()),
                                   "mannwhitney_p": r(mw.pvalue)}
# rejecting wrong advice by whether the participant was initially right
f["wrong_advice_adopt_rate_by_initial"] = assisted[assisted.assigned_advice_correct == 0].groupby(
    ["condition", "init_correct"]).adopt.agg(["mean", "count"]).round(3).reset_index().to_dict("records")
# workload vs performance (participant level)
p_tlx, p_acc = W.groupby("session_id").raw_tlx.mean(), T.groupby("session_id").final_correct.mean()
rho2 = stats.spearmanr(p_tlx, p_acc.loc[p_tlx.index])
f["tlx_vs_final_accuracy_spearman"] = {"rho": r(rho2.statistic), "p": r(rho2.pvalue)}
rho3 = stats.spearmanr(W.set_index("session_id").performance_demand.groupby(level=0).mean(), p_acc)
f["perceived_failure_vs_accuracy_spearman"] = {"rho": r(rho3.statistic), "p": r(rho3.pvalue)}
# cap violations, especially on the risk-error scenario
f["final_cap_violation_rate"] = T.groupby("condition").final_violation.mean().round(3).to_dict()
f["risk_scenario_X4_final_violation"] = T[T.scenario_id == "X4"].groupby("condition").final_violation.mean().round(3).to_dict()
R["factors"] = json.loads(json.dumps(f, default=jdefault))

# Pilot / feasibility gates from report Section 8
R["feasibility_gates"] = {
    "timeouts_at_most_10pct": {"value_pct": R["data_quality"]["timeout_rate_pct"], "pass": R["data_quality"]["timeout_rate_pct"] <= 10},
    "no_advice_accuracy_50_to_90pct": {"value": r(acc_f["A"].mean()), "pass": bool(0.5 <= acc_f["A"].mean() <= 0.9)},
    "logging_complete": {"value": "12 trials and 3 TLX blocks for every completed session",
                         "pass": bool((T.groupby("session_id").size() == 12).all() and (W.groupby("session_id").size() == 3).all())},
}

(OUT / "results.json").write_text(json.dumps(R, indent=2, default=jdefault))

# ---------------------------------------------------------------- 6. figures
import matplotlib  # noqa: E402
matplotlib.use("Agg")
import matplotlib.pyplot as plt  # noqa: E402

COL = {"A": "#596270", "B": "#14a38f", "C": "#7048e8"}
INK, MUTED, GRID = "#17212b", "#5a6875", "#e3e8ec"
GOOD, WARN = "#2f8a4f", "#c2620f"
plt.rcParams.update({
    "font.family": ["Helvetica Neue", "Helvetica", "Arial", "DejaVu Sans"], "font.size": 13,
    "axes.edgecolor": GRID, "axes.labelcolor": MUTED, "axes.titlecolor": INK, "axes.titleweight": "bold",
    "axes.titlesize": 16, "axes.titlelocation": "left", "axes.titlepad": 14, "xtick.color": MUTED, "ytick.color": MUTED,
    "axes.grid": True, "axes.grid.axis": "y", "grid.color": GRID, "grid.linewidth": 0.8, "axes.axisbelow": True,
    "axes.spines.top": False, "axes.spines.right": False, "axes.spines.left": False, "figure.facecolor": "white",
    "savefig.facecolor": "white", "savefig.dpi": 220, "legend.frameon": False, "legend.fontsize": 12,
})
LBL = {c: f"{c}  {NAMES[c]}" for c in CONDS}


def save(fig, name):
    fig.savefig(FIG / name, bbox_inches="tight", pad_inches=0.25)
    # untitled copy for the slide deck, where the slide title carries the message
    (FIG / "deck").mkdir(exist_ok=True)
    for a in fig.axes:
        a.set_title("")
    fig.savefig(FIG / "deck" / name, bbox_inches="tight", pad_inches=0.2)
    plt.close(fig)


# F1 initial -> final accuracy, with advisor benchmark
fig, ax = plt.subplots(figsize=(8, 4.8))
for i, c in enumerate(CONDS):
    mi, loi, hii = mean_ci(acc_i[c]); mf, lof, hif = mean_ci(acc_f[c])
    ax.annotate("", xy=(i + .12, mf * 100), xytext=(i - .12, mi * 100),
                arrowprops=dict(arrowstyle="-|>", color=COL[c], lw=2, mutation_scale=14, shrinkA=6, shrinkB=6))
    ax.errorbar(i - .12, mi * 100, yerr=[[100 * (mi - loi)], [100 * (hii - mi)]], fmt="o", ms=9, mfc="white",
                mec=COL[c], mew=2, ecolor=COL[c], elinewidth=1.4, capsize=0)
    ax.errorbar(i + .12, mf * 100, yerr=[[100 * (mf - lof)], [100 * (hif - mf)]], fmt="o", ms=10, color=COL[c],
                mec="white", mew=1.5, elinewidth=1.4, capsize=0)
    ax.text(i - .2, mi * 100, f"{mi*100:.0f}%", ha="right", va="center", color=MUTED, fontsize=12)
    ax.text(i + .2, mf * 100, f"{mf*100:.0f}%", ha="left", va="center", color=INK, fontsize=13, fontweight="bold")
ax.axhline(75, color=MUTED, ls=(0, (4, 4)), lw=1.2)
ax.text(2.45, 76.2, "advisor alone 75%", ha="right", va="bottom", color=MUTED, fontsize=11)
ax.axhline(100 / 3, color=GRID, lw=1.2)
ax.text(-0.45, 34.5, "chance 33%", ha="left", va="bottom", color=MUTED, fontsize=10.5)
ax.set_xticks(range(3), [LBL[c] for c in CONDS]); ax.set_xlim(-.5, 2.5); ax.set_ylim(20, 90)
ax.set_ylabel("Accuracy (% of trials)")
ax.set_title("Advice raises final accuracy; the explanation adds little on top")
ax.text(0, -0.2, "Hollow = initial choice (before advice)   ·   Filled = final choice   ·   bars: 95% CI over 46 participants",
        transform=ax.transAxes, color=MUTED, fontsize=10.5)
save(fig, "fig1_accuracy_initial_final.png")

# F2 final accuracy split by whether the scenario's advice is correct or a planted error
fig, ax = plt.subplots(figsize=(8, 4.8))
groups = [("advice_correct", "Scenarios where the advice is correct"), ("planted_error", "Scenarios with a planted advice error")]
x = np.arange(2); wbar = 0.25
for j, c in enumerate(CONDS):
    vals = [f["final_accuracy_by_scenario_type"][g][c] * 100 for g, _ in groups]
    bars = ax.bar(x + (j - 1) * (wbar + 0.02), vals, wbar, color=COL[c], label=LBL[c], zorder=3)
    for b, v in zip(bars, vals):
        ax.text(b.get_x() + b.get_width() / 2, v + 1.5, f"{v:.0f}%", ha="center", va="bottom", fontsize=12, color=INK)
ax.set_xticks(x, [g[1] for g in groups]); ax.set_ylim(0, 100); ax.set_ylabel("Final accuracy (%)")
ax.set_title("Explanations help when the advice is right and hurt when it is wrong")
ax.legend(loc="upper right", ncol=1)
save(fig, "fig2_accuracy_by_advice_correctness.png")

# F3 beneficial vs harmful switches, B vs C
fig, ax = plt.subplots(figsize=(8, 4.8))
metrics = [("beneficial_uptake", "Beneficial uptake\n(initially wrong, advice right)"),
           ("harmful_switch", "Harmful switch\n(initially right, advice wrong)"),
           ("adopted_wrong_advice", "Final choice = wrong advice\n(all planted-error trials)")]
x = np.arange(len(metrics)); wbar = 0.34
for j, c in enumerate(["B", "C"]):
    for i, (k, _) in enumerate(metrics):
        d = rel[c][k]; v = d["rate"] * 100; lo, hi = d["ci95"]
        xi = x[i] + (j - .5) * (wbar + 0.03)
        ax.bar(xi, v, wbar, color=COL[c], zorder=3, label=LBL[c] if i == 0 else None)
        ax.errorbar(xi, v, yerr=[[v - lo * 100], [hi * 100 - v]], color=INK, elinewidth=1.2, capsize=0, zorder=4)
        ax.text(xi, 2, f"{d['k']}/{d['n']}", ha="center", va="bottom", fontsize=10.5, color="white", zorder=5, fontweight="bold")
        ax.text(xi + wbar / 2 - 0.01, hi * 100 + 1.5, f"{v:.0f}%", ha="right", va="bottom", fontsize=12, color=INK)
ax.set_xticks(x, [m[1] for m in metrics], fontsize=11.5); ax.set_ylim(0, 105); ax.set_ylabel("Rate (%)")
ax.set_title("With an explanation, people follow the advisor more, right or wrong")
ax.legend(loc="upper left")
save(fig, "fig3_switches.png")

# F4 Raw TLX per participant across conditions
fig, ax = plt.subplots(figsize=(8, 4.8))
for _, row in tlx[CONDS].iterrows():
    ax.plot(range(3), row.values, color=GRID, lw=1, zorder=1)
for i, c in enumerate(CONDS):
    m, lo, hi = mean_ci(tlx[c])
    ax.errorbar(i, m, yerr=[[m - lo], [hi - m]], fmt="o", ms=11, color=COL[c], mec="white", mew=1.5, elinewidth=2, zorder=3)
    ax.text(i + .1, m, f"{m:.1f}", va="center", ha="left", fontsize=13, fontweight="bold", color=INK)
ax.set_xticks(range(3), [LBL[c] for c in CONDS]); ax.set_xlim(-.4, 2.4); ax.set_ylim(0, 80)
ax.set_ylabel("Raw NASA-TLX (0–100)")
pr = R["primary_tlx_C_minus_B"]
ax.set_title("Perceived workload did not change across conditions")
ax.text(0, -0.24, f"Grey lines: individual participants.\nPrimary contrast C − B = {pr['mean_diff']:+.2f} points, "
        f"95% CI [{pr['ci95'][0]:.2f}, {pr['ci95'][1]:.2f}], p = {pr['p']:.2f}, d_z = {pr['d_z']:.2f}",
        transform=ax.transAxes, color=MUTED, fontsize=10.5)
save(fig, "fig4_tlx.png")

# F5 TLX subscales
fig, ax = plt.subplots(figsize=(8, 4.8))
labels = {"mental": "Mental", "physical": "Physical", "temporal": "Temporal", "performance_demand": "Performance\n(0 = perfect)",
          "effort": "Effort", "frustration": "Frustration"}
x = np.arange(6); wbar = 0.26
for j, c in enumerate(CONDS):
    ax.bar(x + (j - 1) * (wbar + 0.02), sub.loc[c, list(labels)], wbar, color=COL[c], label=LBL[c], zorder=3)
ax.set_xticks(x, list(labels.values()), fontsize=11.5); ax.set_ylim(0, 70); ax.set_ylabel("Mean rating (0–100)")
ax.set_title("Mental demand and perceived performance dominate workload")
ax.legend(loc="upper right")
save(fig, "fig5_tlx_subscales.png")

# F6 final decision time
fig, ax = plt.subplots(figsize=(8, 4.8))
for i, c in enumerate(CONDS):
    v = rt_f[c].dropna()
    jit = RNG.uniform(-.12, .12, len(v))
    ax.scatter(i + jit, v, s=22, color=COL[c], alpha=.45, lw=0, zorder=2)
    med = v.median()
    ax.plot([i - .22, i + .22], [med, med], color=INK, lw=2.5, zorder=3)
    ax.text(i + .27, med, f"{med:.1f} s", va="center", fontsize=13, fontweight="bold", color=INK)
ax.set_xticks(range(3), [LBL[c] for c in CONDS]); ax.set_xlim(-.5, 2.6); ax.set_ylim(0, None)
ax.set_ylabel("Final-choice time, participant median (s)")
ax.set_title("Reading the explanation added under a second to the final choice")
save(fig, "fig6_final_rt.png")

# F7 workload by block position (practice / order effect)
fig, ax = plt.subplots(figsize=(8, 4.8))
tp = W.pivot(index="session_id", columns="period", values="raw_tlx")
for _, row in tp.iterrows():
    ax.plot(range(3), row.values, color=GRID, lw=1, zorder=1)
for i, per in enumerate([1, 2, 3]):
    m, lo, hi = mean_ci(tp[per])
    ax.errorbar(i, m, yerr=[[m - lo], [hi - m]], fmt="o", ms=11, color=INK, mec="white", mew=1.5, elinewidth=2, zorder=3)
    ax.text(i + .1, m, f"{m:.1f}", va="center", ha="left", fontsize=13, fontweight="bold", color=INK)
ax.set_xticks(range(3), ["First block", "Second block", "Third block"]); ax.set_xlim(-.4, 2.4); ax.set_ylim(0, 80)
ax.set_ylabel("Raw NASA-TLX (0–100)")
pp = R["factors"]["tlx_period3_minus_period1"]
ax.set_title("Workload fell with practice, whatever the condition")
ax.text(0, -0.24, f"Grey lines: individual participants. Conditions are counterbalanced across blocks.\nThird − first block = {pp['mean_diff']:+.1f} points, "
        f"95% CI [{pp['ci95'][0]:.1f}, {pp['ci95'][1]:.1f}], d_z = {pp['d_z']:.2f}",
        transform=ax.transAxes, color=MUTED, fontsize=10.5)
save(fig, "fig7_tlx_by_block.png")

# F8 error type x condition (final accuracy on the planted-error scenarios)
fig, ax = plt.subplots(figsize=(8, 4.8))
types = [("risk", "Ignores loss cap (X4)"), ("fee", "Ignores fee (Y3)"), ("probability", "Treats odds as 50/50 (Z4)")]
x = np.arange(3); wbar = 0.26
for j, c in enumerate(CONDS):
    vals = [et.loc[(t, c), "mean"] * 100 for t, _ in types]
    bars = ax.bar(x + (j - 1) * (wbar + 0.02), vals, wbar, color=COL[c], label=LBL[c], zorder=3)
    for b, v in zip(bars, vals):
        ax.text(b.get_x() + b.get_width() / 2, v + 1.5, f"{v:.0f}%", ha="center", va="bottom", fontsize=11, color=INK)
ax.set_xticks(x, [t[1] for t in types]); ax.set_ylim(0, 100); ax.set_ylabel("Final accuracy (%)")
ax.text(0, -0.17, "About 15 participants per bar; read as descriptive", transform=ax.transAxes, color=MUTED, fontsize=10.5)
ax.set_title("Explanations hid the loss-cap error; any advice hid the odds error")
ax.legend(loc="upper right")
save(fig, "fig8_error_types.png")

print(json.dumps({k: R[k] for k in ["sample", "data_quality", "primary_tlx_C_minus_B", "secondary_holm", "feasibility_gates"]},
                 indent=1, default=jdefault))
print("Wrote", OUT)
