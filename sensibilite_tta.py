# -*- coding: utf-8 -*-
"""Analyse de sensibilité renforcée et cadre méthodologique pour SIG TTA."""

import numpy as np
import pandas as pd
from scipy.stats import spearmanr

try:
    import plotly.express as px
    import plotly.graph_objects as go
    HAS_PLOTLY = True
except ImportError:
    HAS_PLOTLY = False

POIDS_CLES = ["w_pauv", "w_dsante", "w_decole", "w_analph", "w_chomage", "w_ncs"]


def perturber_poids(
    base: dict,
    n: int = 200,
    amplitude: float = 0.5,
    seed: int = 0,
    methode: str = "uniform",
) -> list[dict]:
    """Génère `n` jeux de poids perturbés tout en conservant à 0 les critères inactifs (`base == 0`).

    Méthodes supportées :
      - "uniform"   : facteur multiplicatif uniforme dans [1 - amplitude, 1 + amplitude]
      - "normal"    : perturbation gaussienne d'écart-type `amplitude / 2` autour de 1
      - "dirichlet" : tirage de Dirichlet autour de la distribution de base (pondéré par `amplitude`)
    """
    n = max(1, int(n))
    amplitude = float(np.clip(amplitude, 0.0, 2.0))
    rng = np.random.default_rng(seed)

    active_keys = [k for k in POIDS_CLES if float(base.get(k, 0.0)) > 0.0]
    scenarios: list[dict] = []

    if methode == "dirichlet" and len(active_keys) >= 2:
        base_vec = np.array([float(base[k]) for k in active_keys], dtype=float)
        norm_base = base_vec / base_vec.sum()
        concentration = max(1.0, 25.0 * (1.15 - min(amplitude, 1.0)))
        alpha = np.maximum(norm_base * concentration, 0.25)
        scale_sum = float(base_vec.sum())
        draws = rng.dirichlet(alpha, size=n) * scale_sum

        for row in draws:
            s = {k: 0.0 for k in POIDS_CLES}
            for k, val in zip(active_keys, row):
                s[k] = float(np.clip(val, 0.0, 1.0))
            scenarios.append(s)
        return scenarios

    for _ in range(n):
        s: dict[str, float] = {}
        for k in POIDS_CLES:
            b = float(base.get(k, 0.0))
            if b <= 0.0:
                s[k] = 0.0
                continue
            if methode == "normal":
                factor = rng.normal(loc=1.0, scale=max(0.02, amplitude / 2.0))
                factor = float(np.clip(factor, max(0.0, 1.0 - amplitude), 1.0 + amplitude))
            else:
                factor = float(rng.uniform(1.0 - amplitude, 1.0 + amplitude))
            s[k] = float(np.clip(b * factor, 0.0, 1.0))
        scenarios.append(s)

    return scenarios


def _classifier_stabilite(amp_rang: int, std_rang: float) -> str:
    if amp_rang <= 3 and std_rang <= 1.2:
        return "🟢 مرتفع (Robuste)"
    if amp_rang <= 8 and std_rang <= 2.8:
        return "🟡 متوسط (Modérée)"
    return "🔴 حساس (Sensible)"


def analyse_sensibilite(
    df_base: pd.DataFrame,
    modele,
    poids_base: dict,
    n: int = 200,
    amplitude: float = 0.5,
    seed: int = 0,
    metrique: str = "ISGPE_Final_Score",
    methode: str = "uniform",
) -> dict:
    """Évalue la robustesse du classement face aux perturbations des poids.

    `modele(df, poids)` doit retourner un DataFrame contenant `code_hcp` et `metrique`.
    """
    base_out = modele(df_base, poids_base)
    base_df = base_out.set_index("code_hcp")
    base_scores = base_df[metrique]
    codes = base_scores.index.tolist()

    nom_map = base_df["nom_commune"].to_dict() if "nom_commune" in base_df.columns else {c: c for c in codes}
    prov_map = base_df["province"].to_dict() if "province" in base_df.columns else {c: "" for c in codes}

    rang_base_series = base_scores.rank(ascending=False, method="min")
    rang_base_arr = rang_base_series.reindex(codes).astype(int).values
    top5_base = set(rang_base_series[rang_base_series <= 5].index)
    top10_base = set(rang_base_series[rang_base_series <= 10].index)

    scenarios = perturber_poids(poids_base, n=n, amplitude=amplitude, seed=seed, methode=methode)
    rangs_list = []
    rhos = []

    for s in scenarios:
        out_scores = modele(df_base, s).set_index("code_hcp")[metrique].reindex(codes)
        rho, _ = spearmanr(base_scores.values, out_scores.values)
        rhos.append(0.0 if np.isnan(rho) else float(rho))
        rangs_list.append(out_scores.rank(ascending=False, method="min").values)

    R = np.vstack(rangs_list)  # (n_scenarios, n_communes)
    rho_arr = np.asarray(rhos, dtype=float)

    q25 = np.percentile(R, 25, axis=0)
    q75 = np.percentile(R, 75, axis=0)
    r_min = R.min(axis=0).astype(int)
    r_max = R.max(axis=0).astype(int)
    r_std = np.round(R.std(axis=0), 2)
    amp_rang = (r_max - r_min).astype(int)

    stab = pd.DataFrame({
        "code_hcp": codes,
        "nom_commune": [nom_map.get(c, c) for c in codes],
        "province": [prov_map.get(c, "") for c in codes],
        "rang_base": rang_base_arr,
        "rang_min": r_min,
        "rang_max": r_max,
        "iqr_rang": np.round(q75 - q25, 2),
        "amplitude_rang": amp_rang,
        "ecart_type_rang": r_std,
        "part_top5_%": np.round(np.mean(R <= 5, axis=0) * 100.0, 1),
        "part_top10_%": np.round(np.mean(R <= 10, axis=0) * 100.0, 1),
        "stabilite": [_classifier_stabilite(int(a), float(sd)) for a, sd in zip(amp_rang, r_std)],
    })
    stab = stab.sort_values(["rang_base", "nom_commune"]).reset_index(drop=True)

    jaccard_top5 = float(np.mean([
        len(top5_base & set(pd.Series(row, index=codes).nsmallest(min(5, len(codes))).index))
        / max(1, len(top5_base | set(pd.Series(row, index=codes).nsmallest(min(5, len(codes))).index)))
        for row in R
    ])) if top5_base else 1.0

    return {
        "rho_moyen": round(float(rho_arr.mean()), 3),
        "rho_median": round(float(np.median(rho_arr)), 3),
        "rho_min": round(float(rho_arr.min()), 3),
        "rho_p05": round(float(np.percentile(rho_arr, 5)), 3),
        "jaccard_top5": round(jaccard_top5, 3),
        "rhos": rho_arr,
        "n_scenarios": len(scenarios),
        "amplitude": amplitude,
        "methode": methode,
        "stabilite": stab,
        "top5_base": sorted(top5_base),
        "top10_base": sorted(top10_base),
    }


def afficher_sensibilite(st, df_base, modele, poids_base, nom_metrique="ISGPE_Final_Score"):
    st.markdown("### 🧪 اختبار متانة الترتيب وتحليل الحساسية (Analyse de sensibilité)")
    st.caption(
        "يختبر هذا التحليل استقرار ترتيب الجماعات عند تغيير أوزان المعايير؛ "
        "كلما اقترب معامل سبيرمان (ρ) من 1 وانخفضت سعة تغير الرتبة، دلّ ذلك على متانة الأولويات."
    )

    c1, c2, c3, c4 = st.columns(4)
    amp = c1.slider("مجال التغيير (±)", 0.1, 1.0, 0.5, 0.1, key="sens_amp")
    n = c2.slider("عدد السيناريوهات", 50, 1000, 300, 50, key="sens_n")
    methode = c3.selectbox(
        "منهجية التشويش",
        options=["uniform", "normal", "dirichlet"],
        format_func=lambda m: {
            "uniform": "توزيع منتظم (Uniform)",
            "normal": "توزيع طبيعي (Normal)",
            "dirichlet": "توزيع ديريشليه (Dirichlet)",
        }[m],
        key="sens_method",
    )
    seed = c4.number_input("البذرة العشوائية (Seed)", min_value=0, max_value=99999, value=42, step=1, key="sens_seed")

    if st.button("🚀 تشغيل اختبار المتانة", type="primary", key="sens_run"):
        with st.spinner("جاري محاكاة السيناريوهات وقياس الاستقرار..."):
            st.session_state["sens_last_result"] = analyse_sensibilite(
                df_base=df_base,
                modele=modele,
                poids_base=poids_base,
                n=int(n),
                amplitude=float(amp),
                seed=int(seed),
                metrique=nom_metrique,
                methode=methode,
            )

    res = st.session_state.get("sens_last_result")
    if not res:
        return

    m1, m2, m3, m4 = st.columns(4)
    m1.metric("متوسط سبيرمان (ρ)", f"{res['rho_moyen']:.3f}", f"P05: {res['rho_p05']:.3f}")
    m2.metric("أدنى معامل سبيرمان", f"{res['rho_min']:.3f}")
    m3.metric("استقرار Top 5 (Jaccard)", f"{res['jaccard_top5']:.2f}")
    m4.metric("عدد السيناريوهات", f"{res['n_scenarios']} ({res['methode']})")

    stab_df = res["stabilite"]
    if HAS_PLOTLY and not stab_df.empty:
        ch1, ch2 = st.columns(2)
        with ch1:
            fig_rho = px.histogram(
                x=res["rhos"],
                nbins=25,
                title="توزيع معامل ارتباط سبيرمان (ρ) عبر السيناريوهات",
                labels={"x": "معامل سبيرمان (ρ)", "y": "عدد السيناريوهات"},
            )
            fig_rho.update_layout(height=300, margin=dict(l=10, r=10, t=35, b=10))
            st.plotly_chart(fig_rho, width="stretch")

        with ch2:
            top_focus = stab_df.nsmallest(min(12, len(stab_df)), "rang_base").sort_values("rang_base", ascending=False)
            fig_rng = go.Figure()
            fig_rng.add_trace(go.Bar(
                y=top_focus["nom_commune"],
                x=top_focus["rang_max"] - top_focus["rang_min"],
                base=top_focus["rang_min"],
                orientation="h",
                name="المدى [Min - Max]",
                opacity=0.65,
            ))
            fig_rng.add_trace(go.Scatter(
                y=top_focus["nom_commune"],
                x=top_focus["rang_base"],
                mode="markers",
                name="الرتبة المرجعية",
                marker=dict(size=9, symbol="diamond"),
            ))
            fig_rng.update_layout(
                title="مجال تغير الرتبة لأكثر 12 جماعة أولوية",
                xaxis_title="الرتبة (الأصغر = أولوية أعلى)",
                height=300,
                margin=dict(l=10, r=10, t=35, b=10),
            )
            st.plotly_chart(fig_rng, width="stretch")

    st.dataframe(stab_df, width="stretch", hide_index=True)
    st.download_button(
        "📥 تحميل تقرير المتانة والحساسية (CSV)",
        stab_df.to_csv(index=False, encoding="utf-8-sig").encode("utf-8-sig"),
        file_name=f"sensibilite_tta_{res['methode']}_amp{int(res['amplitude']*100)}.csv",
        mime="text/csv",
        width="stretch",
    )


METHODOLOGIE_MD = r"""
### الإطار المنهجي والافتراضات العلمية (Cadre méthodologique & Limites)

1. **مصادر المعطيات والتتبع:**
   - يعتمد النظام على بنية بيانات ترابية قابلة للتغذية بالمعطيات الرسمية (مثل إحصاءات السكان والبنية التحتية)، مع الحفاظ على سجل واضح عند العمل على بيانات أولية أو تجريبية.
   - أي نتائج مبنية على معطيات افتراضية أو رموز تجريبية (`DEMO.` أو `99.`) تُعدّ لأغراض المحاكاة والاختبار ولا تغني عن التدقيق الميداني.

2. **الحدود والافتراضات المنهجية:**
   - **التطبيع النسبي (Min-Max):** تُحوَّل المؤشرات إلى سلم `[0, 100]` ضمن العينة المدروسة؛ ولذلك فإن إضافة أو حذف جماعة أو تعديل الأوزان يؤثر على القيم النسبية والرتب.
   - **حساسية ISPE للقيم المتطرفة:** الجمع بين ضعف العرض الخدماتي وارتفاع معامل الاحتكاك المجالي قد يرفع مؤشر `ISPE` بشكل حاد في الجماعات الأشد عزلة.
   - **تقدير المسافات والوصول:** تُحتسب المسافات الكروية (`Haversine`) وتُعدَّل بمعاملات التضاريس (`pente_moy_deg`) ونسبة المسالك غير المعبدة (`taux_pistes_non_revetues`) كتقريب تحليلي للوصول الفعلي.
   - **الارتباط لا يعني السببية:** تعكس المؤشرات تركز الخصاص والهشاشة، بينما تُستخدم المحاكاة لاستكشاف الأثر المحتمل للتدخلات وفق افتراضات التكلفة والنجاعة المحددة.

3. **تفسير اختبار الحساسية:**
   - ارتفاع متوسط `ρ` (قرب `1.0`) واستقرار `Top 5` يشيران إلى أن ترتيب الأولويات متين تجاه تغير الأوزان، بينما تُعرض الجماعات ذات السعة الكبيرة (`amplitude_rang`) بحذر في توصيات القرار.
"""


def afficher_methodologie(st):
    st.markdown(METHODOLOGIE_MD)
