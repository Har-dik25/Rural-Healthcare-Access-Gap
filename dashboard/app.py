from pathlib import Path
from io import BytesIO
from reportlab.pdfgen.canvas import Canvas

import pandas as pd
import plotly.express as px
import streamlit as st

st.set_page_config(page_title="Rural access | India", layout="wide")
mode = st.sidebar.radio("Dataset", ["Government data", "Historical model"])
if mode == "Government data":
    d = pd.read_csv(Path(__file__).with_name("districts.csv"))
    indicators = {
        "Institutional births": "institutional_births",
        "Full vaccination": "fully_vaccinated",
        "Child stunting": "stunted",
        "Child wasting": "wasted",
        "Severe child wasting": "severely_wasted",
        "Underweight children": "underweight",
        "Child anaemia": "children_anaemic",
        "Anaemia in women": "women_anaemic",
        "Improved drinking water": "improved_drinking_water",
        "Improved sanitation": "improved_sanitation",
        "Electricity": "electricity",
        "Women's literacy": "women_literate",
    }
    metrics = [k+"_pct" for k in indicators.values()]
    checks = [len(d)==783, d.dist_lgd.is_unique, d.roster_name.nunique()==112,
              d.roster_name.count()==112, d.district.count()==707,
              d.facility_source.count()==76, d.mapped_sites.count()==52,
              d.district.isna().eq(d.facility_source.notna()).all(),
              d.loc[d.district.isna(),"phc_records"].gt(0).all(),
              d.facility_url.dropna().str.startswith("https://").sum()==76,
              d.lat.between(6,38).all(), d.lon.between(67,98).all(),
              all(d[k].dropna().between(0,100).all() for k in metrics)]
    if not all(checks):
        st.error("Coverage or range check failed. Data unavailable.")
        st.stop()
    st.markdown("""
    <style>
    .block-container{max-width:1480px;padding-top:4rem}
    [data-testid="stMetric"]{border-top:3px solid #179486;padding-top:10px}
    .mast{padding:22px 26px;color:white;background:#103e40;border-radius:14px}
    .mast small{letter-spacing:2px;color:#9dedce;font-weight:bold}
    .mast h1{font-size:clamp(25px,3vw,39px);color:white;padding:4px 0}
    @media(max-width:640px){.block-container{padding:3.8rem 1rem 1rem}.mast{padding:14px}}
    </style>
    <div class="mast"><small>INDIA &nbsp; / &nbsp; HEALTH SURVEY &amp; FACILITY RECORDS</small>
    <h1>District health indicators</h1>
    707 districts with NFHS-5 results and 76 with primary health centre records.</div>
    """,unsafe_allow_html=True)
    st.caption("District-wide survey estimates include urban and rural areas. Map points identify districts, not facilities. Select Historical model in the sidebar for simulated rural access scenarios.")
    a,b,c = st.columns([1.2,1.3,1])
    label = a.selectbox("Map layer",["Data coverage","Primary health centres",*indicators])
    coverage = label=="Data coverage"
    facilities = label=="Primary health centres"
    field = indicators.get(label,"institutional_births")
    value, flag = field+"_pct", field+"_flag"
    states = b.multiselect("State or union territory",sorted(d.stname.unique()),placeholder="All states and UTs")
    search = c.text_input("Search names or LGD code",placeholder="District or alias").strip()
    only = st.checkbox("Aspirational districts only · NITI Aayog roster of 112")
    if only:
        d=d[d.roster_name.notna()]
    if facilities:
        d=d[d.facility_source.notna()]
    if states:
        d=d[d.stname.isin(states)]
    if search:
        names=d[["dtname","district","roster_name","dist_lgd"]].astype("string").fillna("").agg(" | ".join,axis=1)
        d=d[names.str.contains(search,case=False,regex=False)]
    if d.empty:
        st.info("No district matches. Try clearing a filter.")
        st.stop()
    d=d.copy()
    d["District"]=d.dtname+" · "+d.stname
    d["Source type"]="NFHS-5"
    d.loc[d.facility_source.notna(),"Source type"]="State records"
    d.loc[d.mapped_sites.notna(),"Source type"]="NIC map"
    d["Status"]=d[flag].astype("string").fillna("Reported").str.replace("_"," ").str.capitalize()
    d.loc[d.district.isna(),"Status"]="Facility data only"
    d.loc[d[value].isna() & d.Status.eq("Reported"),"Status"]="Unavailable"
    d["Result"]=d[value].map(lambda n: f"{n:.1f}%" if pd.notna(n) else "Unavailable")
    d["Period"]=d.period.fillna(d.facility_period)
    if coverage or facilities:
        d["Result"]=d.phc_records.map(lambda n: f"{n:.0f} PHC records" if pd.notna(n) else "NFHS-5 survey")
        d["Status"]=d.facility_scope.fillna("District survey")
    else:
        d.loc[d.district.isna(),"Period"]="No NFHS-5 result"
    cols=st.columns(4)
    for col,(title,count) in zip(cols,[("Mapped districts",len(d)),("Aspirational",d.roster_name.count()),
                                    ("NFHS-5 districts",d.district.count()),("Facility districts",d.facility_source.count())]):
        col.metric(title,int(count))
    overview,profile,records=st.tabs(["Map","District","Data & sources"])
    with overview:
        st.subheader(label if coverage or facilities else label+" (%)")
        if coverage or facilities:
            st.caption("Choose Primary health centres to isolate the 76 districts without separate survey results. Colours distinguish sources. Counts vary in scope and year.")
        else:
            st.caption(f"{d[value].count()} of {len(d)} districts have a result. Darker teal indicates higher percentages. Grey marks missing results.")
        import plotly.graph_objects as go
        fig=go.Figure()
        for source_name,color in ({"NFHS-5":"#107570","NIC map":"#cb630b","State records":"#7351b4"}.items() if coverage or facilities else []):
            group=d[d["Source type"].eq(source_name)]
            if group.empty:
                continue
            fig.add_trace(go.Scattermap(lat=group.lat,lon=group.lon,mode="markers",name=source_name,
                marker=dict(size=11,color=color),customdata=group[["District","Result","Status","Period"]].values,
                hovertemplate="<b>%{customdata[0]}</b><br>%{customdata[1]} · %{customdata[2]}<br>%{customdata[3]}<extra></extra>"))
        for missing in ([] if coverage or facilities else [False,True]):
            group=d[d[value].isna()==missing]
            if group.empty:
                continue
            marker=dict(size=10,color="#939da8") if missing else dict(size=12,color=group[value],
                colorscale=["#efd598","#6ac4af","#004b50"],showscale=True,colorbar=dict(thickness=12,ticksuffix="%"))
            fig.add_trace(go.Scattermap(lat=group.lat,lon=group.lon,mode="markers",marker=marker,
                customdata=group[["District","Result","Status","Period"]].fillna("—").values,
                hovertemplate="<b>%{customdata[0]}</b><br>%{customdata[1]} · %{customdata[2]}<br>%{customdata[3]}<extra></extra>"))
        import math
        span=max(d.lat.max()-d.lat.min(),d.lon.max()-d.lon.min(),.15)
        fig.update_layout(map=dict(style="carto-positron",center=dict(lat=(d.lat.max()+d.lat.min())/2,
            lon=(d.lon.max()+d.lon.min())/2),zoom=min(9,math.log2(225/span))),height=470,
            margin=dict(t=0,l=0,r=0,b=0),showlegend=coverage or facilities,legend=dict(orientation="h"))
        st.plotly_chart(fig,width="stretch")
        st.caption("Survey boundaries can differ from the mapped districts. Missing values stay blank. Small samples require caution.")
        if coverage or facilities:
            st.dataframe(d[["District","dist_lgd","Source type","Period","phc_records","Status","facility_url"]].rename(
                columns={"dist_lgd":"LGD","phc_records":"PHC records","Status":"Measure"}),
                column_config={"facility_url":st.column_config.LinkColumn("Facility source",display_text="Open")},
                hide_index=True,width="stretch")
        else:
            st.dataframe(d[["District","dist_lgd","district","period",value,"Status"]].rename(columns={
                "dist_lgd":"LGD","district":"Survey name","period":"Period",value:label+" (%)"}),hide_index=True,width="stretch")
    with profile:
        options=d.set_index("dist_lgd").District.to_dict()
        code=st.selectbox("District",list(options),format_func=options.get)
        row=d[d.dist_lgd==code].iloc[0]
        st.subheader(row.District)
        st.caption(f"LGD {code} · Interior point {row.lat:.6f}° N, {row.lon:.6f}° E")
        if pd.notna(row.roster_name):
            st.write("NITI Aayog listing · "+row.roster_name)
        lines=[row.District,f"LGD {code} | {row.lat:.6f} N, {row.lon:.6f} E"]
        if pd.isna(row.district):
            st.metric(row.facility_scope,int(row.phc_records))
            st.write(f"{row.facility_source} · {row.facility_period}")
            lines.extend([f"{row.facility_scope} | {int(row.phc_records)}",
                          f"{row.facility_source} | {row.facility_period}"])
            if pd.notna(row.mapped_sites):
                lines.extend([f"{int(row.mapped_sites)} distinct mapped locations across all facility types.",
                              "Archive coverage is partial. Current operating status is unknown."])
                st.caption(" ".join(lines[-2:]))
            if code==779:
                st.warning("The Sanchor polygon overlaps Jalore. These locations are counted once in the supplement.")
            st.link_button("Open facility source",row.facility_url)
            st.info("No separate NFHS-5 record. Facility counts cannot substitute for survey percentages.")
        else:
            lines.append(f"NFHS-5 | {row.state} | {row.district} | {row.period}")
            st.write(lines[-1])
            items=[]
            for title,k in indicators.items():
                result=row[k+"_pct"]
                note=row[k+"_flag"]
                items.append([title,f"{result:.1f}%" if pd.notna(result) else "—",
                              note.replace("_"," ") if pd.notna(note) else ""])
            st.dataframe(pd.DataFrame(items,columns=["Indicator","Result","Sample note"]),hide_index=True,width="stretch")
            lines.extend("   ".join(item) for item in items)
            st.link_button("Open archived district fact sheet",row.source_url)
        report=BytesIO()
        pdf=Canvas(report)
        pdf.setFillColorRGB(.06,.23,.24)
        pdf.setFont("Helvetica-Bold",19)
        pdf.drawString(38,786,"India | District health indicators")
        pdf.setFont("Helvetica",11)
        for i,line in enumerate(lines):
            pdf.drawString(38,740-30*i,line)
        if pd.notna(row.district):
            pdf.drawString(38,190,"NFHS-5, MoHFW and IIPS | Derived table by India Geodata, CC BY 4.0.")
        else:
            pdf.drawString(38,190,"Facility records only. No separate NFHS-5 survey results.")
            pdf.linkURL(row.facility_url,(38,212,260,232))
            pdf.drawString(38,216,"Open source record")
        pdf.drawString(38,166,"District-wide results. Historical survey boundaries may differ from the LGD map.")
        pdf.drawString(38,142,"LGD/BharatMaps via Indian Open Maps | District point, not a facility location.")
        pdf.save()
        st.download_button("Download district PDF",report.getvalue(),f"district-{code}.pdf","application/pdf")
    with records:
        st.download_button("Download selected districts",d.assign(map_layer=label).to_csv(index=False),"india-district-health.csv","text/csv")
        st.markdown("""
        **Facility supplement** · 52 districts use distinct primary health centre (PHC) coordinates in the
        [NIC HealthGIS archive](https://github.com/yashveeeeeeer/india-geodata/blob/main/data/healthcare/facilities/metadata.json).
        We matched state names and counted locations inside LGD boundaries. Sanchor overlaps Jalore and is counted once.
        The archive is undated and incomplete. These figures cannot establish present operating capacity.

        **State records** · 24 districts use six government sources. Manipur combines rural and urban PHCs.
        Mizoram counts PHCs submitting medical certification of cause of death returns. Sikkim counts HWC-PHCs
        listed under district hospital jurisdictions. Meghalaya uses the district summary. Dates and definitions
        vary, so avoid adding or ranking counts across sources.

        **Survey** · [MoHFW and IIPS NFHS-5](https://www.nfhsiips.in/nfhsuser/publication.php), 2019–21 provisional fact sheets.
        [India Geodata derived table](https://github.com/yashveeeeeeer/india-geodata/tree/main/data/healthcare/nfhs5-districts)
        under [CC BY 4.0](https://creativecommons.org/licenses/by/4.0/). We joined 707 survey records by state and district names and reviewed aliases.
        Results describe the original survey geography. No estimates were copied to new districts.

        **Map** · 783 distinct positive LGD codes from [BharatMaps via Indian Open Maps and DataMeet](https://github.com/ramSeraph/indian_admin_boundaries/releases/tag/districts).
        Each rounded point was checked inside its district polygon. Two uncoded shapes were excluded.
        This is a boundary snapshot, not a current administrative census.

        **Aspirational districts** · [NITI Aayog list of 112](https://www.niti.gov.in/sites/default/files/2023-07/List-of-112-Aspirational-Districts%20%281%29.pdf).
        98 normalized name matches and 14 aliases. Alluri Sitharama Raju, Parvathipuram Manyam and Soreng have facility records.
        """)
        st.dataframe(d[["facility_source","facility_period","facility_scope","facility_url"]].dropna().drop_duplicates(),
                     column_config={"facility_url":st.column_config.LinkColumn("Source",display_text="Open")},hide_index=True)
        st.dataframe(d.loc[d.roster_name.notna(),["roster_name","dist_lgd","dtname","district","lat","lon"]],hide_index=True)
    st.stop()
source = Path(__file__).resolve().parents[1] / "data/processed/district_summary.csv"
data = pd.read_csv(source).drop(columns=[
    "institutional_births_pct", "full_immunization_pct", "anc_4_visits_pct",
    "child_stunting_pct", "nearest_phc_name", "used_fallback", "is_aspirational_district"
])
# Exact state + district matches, ignoring case, spaces and punctuation, July 2023 roster.
matched_codes = {18324, 18303, 18325, 18301, 18302, 18318, 18326, 10209, 10235, 10225, 10222, 10236, 10238, 10212, 10223, 10216, 10237, 10228, 10206, 22414, 22417, 22404, 22411, 22415, 22408, 24487, 6087, 2023, 1008, 1001, 20347, 20362, 20346, 20349, 20351, 20366, 20365, 20359, 20356, 20353, 20358, 20368, 20357, 20361, 20364, 20352, 20367, 29559, 29580, 32590, 23441, 23425, 23428, 23458, 23442, 23463, 23443, 27508, 27497, 27525, 27502, 14280, 17297, 15281, 13269, 21393, 21383, 21389, 21395, 21390, 21398, 21399, 21394, 21396, 3042, 8128, 8114, 8107, 8117, 33626, 33625, 16291, 9180, 9182, 9196, 9171, 9172, 9184, 9200, 5067, 20355, 21397}
unmatched = "Andhra Pradesh Alluri Sitharamaraju • Andhra Pradesh Parvathipuram Manyam • Andhra Pradesh Y.S.R. Kadapa • Arunachal Pradesh Namsai • Bihar Purnea • Chhattisgarh Dantewada • Chhattisgarh Kanker • Chhattisgarh Kondagaon • Chhattisgarh Sukma • Gujarat Dahod • Jharkhand Hazaribag • Madhya Pradesh Khandwa • Punjab Ferozepur • Rajasthan Dholpur • Sikkim Soreng • Telangana Asifabad • Telangana Bhadradri-Kothagudem • Telangana Bhupalpally • Uttar Pradesh Shravasti • Uttarakhand Haridwar"
data["niti_name_match"] = data.district_code.isin(matched_codes)
data = data.drop(columns=["centroid_lat","centroid_lon"])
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
if st.checkbox("Historical model only · 92 exact names. See Government data for all 112"):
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



