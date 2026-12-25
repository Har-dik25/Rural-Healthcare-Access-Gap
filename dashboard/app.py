from pathlib import Path
from io import BytesIO
from reportlab.pdfgen.canvas import Canvas

import pandas as pd
import plotly.express as px
import streamlit as st

st.set_page_config(page_title="Rural access | India", layout="wide")
source = Path(__file__).resolve().parents[1] / "data/processed/district_summary.csv"
data = pd.read_csv(source).drop(columns=[
    "institutional_births_pct", "full_immunization_pct", "anc_4_visits_pct",
    "child_stunting_pct", "nearest_phc_name", "used_fallback", "is_aspirational_district"
])
# Exact state + district matches, ignoring case, spaces and punctuation, July 2023 roster.
matched_codes = {18324, 18303, 18325, 18301, 18302, 18318, 18326, 10209, 10235, 10225, 10222, 10236, 10238, 10212, 10223, 10216, 10237, 10228, 10206, 22414, 22417, 22404, 22411, 22415, 22408, 24487, 6087, 2023, 1008, 1001, 20347, 20362, 20346, 20349, 20351, 20366, 20365, 20359, 20356, 20353, 20358, 20368, 20357, 20361, 20364, 20352, 20367, 29559, 29580, 32590, 23441, 23425, 23428, 23458, 23442, 23463, 23443, 27508, 27497, 27525, 27502, 14280, 17297, 15281, 13269, 21393, 21383, 21389, 21395, 21390, 21398, 21399, 21394, 21396, 3042, 8128, 8114, 8107, 8117, 33626, 33625, 16291, 9180, 9182, 9196, 9171, 9172, 9184, 9200, 5067, 20355, 21397}
unmatched = "Andhra Pradesh Alluri Sitharamaraju • Andhra Pradesh Parvathipuram Manyam • Andhra Pradesh Y.S.R. Kadapa • Arunachal Pradesh Namsai • Bihar Purnea • Chhattisgarh Dantewada • Chhattisgarh Kanker • Chhattisgarh Kondagaon • Chhattisgarh Sukma • Gujarat Dahod • Jharkhand Hazaribag • Madhya Pradesh Khandwa • Punjab Ferozepur • Rajasthan Dholpur • Sikkim Soreng • Telangana Asifabad • Telangana Bhadradri-Kothagudem • Telangana Bhupalpally • Uttar Pradesh Shravasti • Uttarakhand Haridwar"
data["niti_name_match"] = data.district_code.isin(matched_codes)
data["data_status"] = "Model estimates, historical district boundaries"
budget = pd.read_csv(source.with_name("budget_optimizer.csv"))


def validate():
    weights = dict(doctor_gap_score=.30, phc_density_score=.25, travel_time_score=.20,
                   vacancy_score=.15, facility_quality_score=.10)
    score = sum(data[k] * w for k, w in weights.items())
    radius = ((data.area_sqkm / data.phc_count.clip(lower=1)).clip(lower=10) / 3.14159265)**.5
    speed = pd.Series(42, index=data.index).mask(data.is_desert_district.eq(1), 30).mask(data.is_hilly_district.eq(1), 22)
    minutes = (radius * 84 / speed).clip(6, 120)
    costs = 12 * budget.doctors_to_moderate + 150 * budget.phcs_to_moderate
    return {
        "Unique district IDs": data.district_code.is_unique and len(data) == 640,
        "Roster matches": data.niti_name_match.sum() == 92,
        "Staffing arithmetic": (data.sanctioned_doctors - data.in_position_doctors == data.doctor_vacancy).all(),
        "Index within rounding tolerance": (score - data.access_gap_index).abs().le(.101).all(),
        "National ranks including ties": data.access_gap_index.rank(method="min",ascending=False).eq(data.national_rank).all(),
        "State ranks including ties": data.groupby("state_name").access_gap_index.rank(method="min",ascending=False).eq(data.state_rank).all(),
        "Coordinate range only": (data.centroid_lat.between(6,38) & data.centroid_lon.between(67,98)).all(),
        "Travel model within 0.1 minute": (minutes-data.travel_time_minutes).abs().le(.101).all(),
        "Scenario costs": (costs == budget.cost_to_moderate_lakhs).all() and (costs/100-budget.cost_to_moderate_cr).abs().lt(.006).all(),
        "Efficiency ordering": (budget.population_2024_rural/costs).loc[budget.sort_values("cost_efficiency_rank").index].is_monotonic_decreasing,
    }


checks = validate()
tiers = {"Critical": "#bc4536", "Serious": "#ce811c", "Moderate": "#3676a2", "Adequate": "#138477"}
st.markdown("""
<style>
.block-container {padding-top:3.5rem; max-width:1450px}
[data-testid="stMetric"] {border-top:3px solid #20998c;padding:12px 0}
.hero {background:#103839;color:white;padding:24px 28px;border-radius:14px}
.hero small {letter-spacing:2px;color:#99e2cd;font-weight:700}
.hero h1 {color:white;font-size:clamp(26px,3vw,39px);padding:6px 0}
@media(max-width:640px){
.block-container{padding:3.5rem 1rem 1rem}
.hero{padding:16px}
[data-testid="stMetric"]{padding:4px 0}
[data-testid="stMetricValue"]{font-size:1.45rem}
}
</style>
<div class="hero"><small>INDIA &nbsp; / &nbsp; 2024 RURAL POPULATION ESTIMATES</small>
<h1>Rural healthcare access</h1>
Compare district gaps in staffing, facilities and travel time.</div>
""", unsafe_allow_html=True)
st.caption("Exploratory model • Includes estimated district values. Verify against local records before making funding or care decisions.")

a, b, c = st.columns([2, 1.5, 1.5])
states = a.multiselect("State or union territory", sorted(data.state_name.unique()), placeholder="All states and UTs")
selected = b.multiselect("National gap tier", list(tiers), placeholder="All tiers")
query = c.text_input("District", placeholder="Search by name").strip()
df = data[data.district_name.str.contains(query, case=False, regex=False)]
if states:
    df = df[df.state_name.isin(states)]
if selected:
    df = df[df.agi_tier.isin(selected)]
if st.checkbox("Aspirational districts · 92 exact name matches out of 112"):
    df = df[df.niti_name_match]
if df.empty:
    st.info("No matching districts. Clear a filter or shorten the district name.")
    st.stop()

critical = df[df.agi_tier.eq("Critical")]
cols = st.columns(5)
for col, (label, value) in zip(cols, [
    ("Districts", len(df)),
    ("Critical districts", len(critical)),
    ("Rural residents in critical districts", f"{critical.population_2024_rural.sum():,}"),
    ("Doctor vacancies", f"{df.doctor_vacancy.sum():,}"),
    ("Mean travel time", f"{df.travel_time_minutes.mean():.1f} min"),
]):
    col.metric(label, value)

overview, detail, records = st.tabs(["Overview", "Profile", "Data"])
df = df.assign(place=df.district_name + " · " + df.state_name)
with overview:
    left, right = st.columns([1.6, 1])
    with left:
        st.subheader("Largest gaps")
        metrics = {"Access gap index": "access_gap_index", "Doctor vacancies": "doctor_vacancy",
                   "Travel minutes": "travel_time_minutes"}
        choice = st.radio("Rank by", list(metrics), horizontal=True, label_visibility="collapsed")
        key = metrics[choice]
        top = df.nlargest(10, key)
        fig = px.bar(top, x=key, y="place", color="agi_tier", orientation="h",
                     color_discrete_map=tiers, text_auto=True, labels={key: choice, "place": "", "agi_tier": "Tier"})
        fig.update_yaxes(categoryorder="array", categoryarray=top.place.tolist()[::-1])
        fig.update_layout(showlegend=False, height=390, margin=dict(t=8,b=8))
        st.plotly_chart(fig, width="stretch")
    with right:
        st.subheader("National tiers in selection")
        st.caption("Tiers stay fixed when you filter.")
        counts = df.agi_tier.value_counts()
        for tier, color in tiers.items():
            n = counts.get(tier, 0)
            st.markdown(f"""**{tier}** &nbsp; {n} districts · {n/len(df):.1%}
            <div style="background:#87999933;border-radius:6px;margin-bottom:15px">
            <div style="background:{color};height:10px;border-radius:6px;width:{100*n/len(df)}%"></div></div>""", unsafe_allow_html=True)
        st.caption("Critical identifies the highest quarter of index scores nationally. It is a relative ranking, not a clinical threshold.")
    st.subheader("Estimated district locations")
    st.caption("Approximate points only. Locations are generated and may fall outside district boundaries. Travel time uses facility density and assumed speeds, without road routing.")
    if checks["Coordinate range only"]:
        geo = px.scatter_geo(df, lat="centroid_lat", lon="centroid_lon", color="agi_tier",
                             color_discrete_map=tiers, hover_name="place", hover_data=["access_gap_index","travel_time_minutes"],
                             labels={"agi_tier":"Tier"}, projection="mercator")
        geo.update_geos(fitbounds="locations" if len(df)>1 else False, showland=True, landcolor="#dce9e7",
                        showcountries=False, showcoastlines=True, showframe=False)
        if len(df)==1:
            geo.update_geos(center=dict(lat=df.iloc[0].centroid_lat,lon=df.iloc[0].centroid_lon), projection_scale=15)
        geo.update_layout(margin=dict(t=0,b=0,l=0,r=0),legend=dict(orientation="h"))
        st.plotly_chart(geo,width="stretch")
with detail:
    code = st.selectbox("Choose a district", df.sort_values("place").district_code.tolist(),
                        format_func=df.set_index("district_code").place.to_dict().get)
    row = df[df.district_code.eq(code)].iloc[0]
    st.subheader(f"{row.place} · {row.agi_tier}")
    st.write(f"National rank {row.national_rank} of {len(data)} by gap size. Higher scores indicate larger gaps.")
    fields = {"Access gap index":"access_gap_index", "Infrastructure gap":"infra_gap_index",
              "Staffing gap":"staffing_gap_index", "Doctor vacancies":"doctor_vacancy",
              "Primary health centres":"phc_count", "Travel minutes":"travel_time_minutes"}
    st.table(pd.DataFrame({"District": [row[k] for k in fields.values()],
                           "Selection mean": [df[k].mean() for k in fields.values()],
                           "National mean": [data[k].mean() for k in fields.values()]},
                          index=list(fields)).style.format("{:,.1f}"))
    report = BytesIO()
    pdf = Canvas(report)
    pdf.setFillColorRGB(.06,.22,.22)
    pdf.rect(0,702,596,140,fill=1,stroke=0)
    pdf.setFillColorRGB(1,1,1)
    pdf.setFont("Helvetica-Bold",16)
    pdf.drawString(36,790,"Rural healthcare access | District profile")
    pdf.setFont("Helvetica",12)
    pdf.drawString(36,755,row.place)
    pdf.drawString(36,728,f"National rank {row.national_rank} of {len(data)}   /   {row.agi_tier}")
    pdf.setFillColorRGB(.06,.22,.22)
    pdf.drawString(36,657,"Metric")
    pdf.drawRightString(350,657,"District")
    pdf.drawRightString(540,657,"National mean")
    for i,(label,k) in enumerate(fields.items()):
        y = 615-i*42
        pdf.drawString(36,y,label)
        pdf.drawRightString(350,y,f"{row[k]:,.1f}")
        pdf.drawRightString(540,y,f"{data[k].mean():,.1f}")
    pdf.drawString(36,320,"Source: district_summary.csv | 2024 model, historical boundaries.")
    pdf.drawString(36,295,"Estimates only. Verify staffing, facilities and travel locally before use.")
    pdf.save()
    st.download_button("Download district PDF",report.getvalue(),f"district-{code}.pdf","application/pdf")
    scenario = budget[budget.district_code.eq(code)]
    if not scenario.empty and checks["Scenario costs"]:
        st.subheader("Illustrative budget")
        s = scenario.iloc[0]
        hires = st.number_input("Doctors",0,int(row.doctor_vacancy),int(s.doctors_to_moderate))
        buildings = st.number_input("New primary health centres",0,value=int(s.phcs_to_moderate))
        st.metric("Estimated cost",f"₹{12*hires+150*buildings:,} lakh")
        st.caption("Model assumptions per doctor and centre are ₹12 lakh and ₹150 lakh respectively. These inputs do not predict a tier change or lives saved.")
with records:
    st.write("Means give each district equal weight. Population totals cover entire districts. Staffing, locations, facilities and travel are estimates.")
    st.markdown("**India, NFHS-5** · 88.6% institutional births and 58.1% of mothers with at least four antenatal visits. [Government release](https://www.pib.gov.in/PressReleasePage.aspx?PRID=1895025). National figures stay fixed across filters. Modelled district outcomes are excluded.")
    with st.expander("Coverage and checks"):
        st.markdown("[NITI Aayog roster](https://www.niti.gov.in/sites/default/files/2023-07/List-of-112-Aspirational-Districts%20%281%29.pdf) · The historical dataset flagged 94 districts by partial name. Exact state and district matching leaves these 20 unresolved, including spelling and boundary differences.")
        st.write(unmatched)
        st.write("Index weights are 30% doctor gap, 25% centre density, 20% travel, 15% vacancy and 10% facility quality.")
        for label, passed in checks.items():
            st.write(("Pass · " if passed else "Review · ") + label)
    st.download_button("Download filtered CSV", df[data.columns].to_csv(index=False), "districts.csv", "text/csv")
    st.dataframe(df.sort_values("national_rank")[["national_rank","district_name","state_name","agi_tier",
                 "access_gap_index","doctor_vacancy","phc_count","travel_time_minutes","population_2024_rural"]],
                 hide_index=True, width="stretch")

