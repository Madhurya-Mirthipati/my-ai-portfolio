
import os
import json
import streamlit as st
import pandas as pd
import plotly.express as px
from groq import Groq
from dotenv import load_dotenv

# ---------------- CONFIGURATION ----------------

load_dotenv()

st.set_page_config(
    page_title="Appointment No-Show Analytics",
    page_icon="🏥",
    layout="wide"
)

st.title("🏥 Hospital Appointment No-Show Analytics")
st.caption("AI-powered analysis, SMS reminders and operational recommendations")

# ---------------- LOAD DATA ----------------

st.sidebar.header("📂 Dataset")

uploaded_file = st.sidebar.file_uploader(
    "Upload appointments.csv",
    type=["csv"]
)

if uploaded_file:
    df = pd.read_csv(uploaded_file)
elif os.path.exists("appointments.csv"):
    df = pd.read_csv("appointments.csv")
else:
    st.warning("Please upload your appointments.csv file.")
    st.stop()

required_columns = [
    "appointment_id",
    "department",
    "weekday",
    "time_slot",
    "days_booked_ahead",
    "sms_sent",
    "no_show"
]

missing = [c for c in required_columns if c not in df.columns]

if missing:
    st.error(f"Missing columns: {missing}")
    st.stop()

df["no_show"] = df["no_show"].astype(str).str.strip().str.title()
df["sms_sent"] = df["sms_sent"].astype(str).str.strip().str.title()

df["days_booked_ahead"] = pd.to_numeric(
    df["days_booked_ahead"], errors="coerce"
)

df = df.dropna(subset=["no_show", "weekday", "time_slot"])

# ---------------- SIDEBAR FILTERS ----------------

st.sidebar.header("🔍 Filters")

departments = st.sidebar.multiselect(
    "Department",
    sorted(df["department"].dropna().unique()),
    default=sorted(df["department"].dropna().unique())
)

weekdays = [
    "Monday", "Tuesday", "Wednesday",
    "Thursday", "Friday", "Saturday", "Sunday"
]

selected_days = st.sidebar.multiselect(
    "Weekday",
    sorted(df["weekday"].dropna().unique()),
    default=sorted(df["weekday"].dropna().unique())
)

filtered_df = df[
    df["department"].isin(departments) &
    df["weekday"].isin(selected_days)
].copy()

if filtered_df.empty:
    st.warning("No appointments found for the selected filters.")
    st.stop()

# ---------------- KPI METRICS ----------------

total = len(filtered_df)

no_show_df = filtered_df[
    filtered_df["no_show"] == "Yes"
]

no_show_count = len(no_show_df)

no_show_rate = (
    no_show_count / total * 100 if total else 0
)

attended = total - no_show_count

col1, col2, col3, col4 = st.columns(4)

col1.metric("Total Appointments", total)
col2.metric("No-Shows", no_show_count)
col3.metric("Attendance", attended)
col4.metric("No-Show Rate", f"{no_show_rate:.1f}%")

st.divider()

# ---------------- NO-SHOW PATTERNS ----------------

st.header("📊 Top No-Show Patterns")

if no_show_count > 0:

    dept_pattern = (
        filtered_df.groupby("department")
        .agg(
            Total=("no_show", "size"),
            No_Shows=("no_show", lambda x: (x == "Yes").sum())
        )
    )

    dept_pattern["No_Show_Rate"] = (
        dept_pattern["No_Shows"] /
        dept_pattern["Total"] * 100
    )

    dept_pattern = dept_pattern.sort_values(
        "No_Show_Rate", ascending=False
    )

    day_pattern = (
        filtered_df.groupby("weekday")
        .agg(
            Total=("no_show", "size"),
            No_Shows=("no_show", lambda x: (x == "Yes").sum())
        )
    )

    day_pattern["No_Show_Rate"] = (
        day_pattern["No_Shows"] /
        day_pattern["Total"] * 100
    )

    slot_pattern = (
        filtered_df.groupby("time_slot")
        .agg(
            Total=("no_show", "size"),
            No_Shows=("no_show", lambda x: (x == "Yes").sum())
        )
    )

    slot_pattern["No_Show_Rate"] = (
        slot_pattern["No_Shows"] /
        slot_pattern["Total"] * 100
    )

    lead_pattern = filtered_df.copy()

    lead_pattern["Booking_Group"] = pd.cut(
        lead_pattern["days_booked_ahead"],
        bins=[-1, 3, 7, 14, 30, float("inf")],
        labels=["0-3 days", "4-7 days", "8-14 days",
                "15-30 days", "Above 30 days"]
    )

    lead_pattern = lead_pattern.groupby(
        "Booking_Group", observed=True
    ).agg(
        Total=("no_show", "size"),
        No_Shows=("no_show", lambda x: (x == "Yes").sum())
    )

    lead_pattern["No_Show_Rate"] = (
        lead_pattern["No_Shows"] /
        lead_pattern["Total"] * 100
    )

    sms_pattern = (
        filtered_df.groupby("sms_sent")
        .agg(
            Total=("no_show", "size"),
            No_Shows=("no_show", lambda x: (x == "Yes").sum())
        )
    )

    sms_pattern["No_Show_Rate"] = (
        sms_pattern["No_Shows"] /
        sms_pattern["Total"] * 100
    )

    c1, c2 = st.columns(2)

    with c1:
        st.subheader("Department-wise No-Show Rate")
        st.dataframe(
            dept_pattern.round(2),
            use_container_width=True
        )

    with c2:
        st.subheader("Time Slot-wise No-Show Rate")
        st.dataframe(
            slot_pattern.round(2),
            use_container_width=True
        )

    st.subheader("Booking Lead-Time Pattern")
    st.dataframe(
        lead_pattern.round(2),
        use_container_width=True
    )

    st.subheader("SMS Reminder Comparison")
    st.dataframe(
        sms_pattern.round(2),
        use_container_width=True
    )

else:
    st.info("No no-show records found in the selected data.")

st.divider()

# ---------------- HEATMAP ----------------

st.header("🔥 No-Show Heatmap")

day_order = [
    "Monday", "Tuesday", "Wednesday",
    "Thursday", "Friday", "Saturday", "Sunday"
]

slot_order = ["Morning", "Afternoon", "Evening"]

heat_df = filtered_df.copy()

heat_df["no_show_flag"] = (
    heat_df["no_show"] == "Yes"
).astype(int)

heat_data = heat_df.pivot_table(
    index="weekday",
    columns="time_slot",
    values="no_show_flag",
    aggfunc="mean",
    observed=False
) * 100

heat_data = heat_data.reindex(
    index=[d for d in day_order if d in heat_data.index],
    columns=[s for s in slot_order if s in heat_data.columns]
)

fig = px.imshow(
    heat_data,
    text_auto=".1f",
    color_continuous_scale="Reds",
    aspect="auto",
    labels={
        "x": "Time Slot",
        "y": "Weekday",
        "color": "No-Show Rate (%)"
    },
    title="No-Show Rate: Weekday vs Time Slot"
)

st.plotly_chart(fig, use_container_width=True)

st.caption(
    "Each cell shows the percentage of appointments marked as no-show "
    "for that weekday and time slot. Blank cells indicate no records."
)

# ---------------- OPERATIONAL RECOMMENDATIONS ----------------

st.divider()
st.header("💡 Operational Recommendations")

recommendations = []

if no_show_count > 0:

    highest_dept = dept_pattern["No_Show_Rate"].idxmax()
    highest_dept_rate = dept_pattern.loc[
        highest_dept, "No_Show_Rate"
    ]

    highest_slot = slot_pattern["No_Show_Rate"].idxmax()
    highest_slot_rate = slot_pattern.loc[
        highest_slot, "No_Show_Rate"
    ]

    recommendations.append(
        f"**Department:** {highest_dept} has the highest observed "
        f"no-show rate ({highest_dept_rate:.1f}%). "
        "Review its booking and reminder process."
    )

    recommendations.append(
        f"**Time slots:** {highest_slot} has the highest observed "
        f"no-show rate ({highest_slot_rate:.1f}%). "
        "Consider testing alternative appointment timings."
    )

    if not lead_pattern.empty:
        highest_lead = lead_pattern["No_Show_Rate"].idxmax()
        lead_rate = lead_pattern.loc[
            highest_lead, "No_Show_Rate"
        ]

        recommendations.append(
            f"**Advance booking:** The {highest_lead} booking group "
            f"has a {lead_rate:.1f}% no-show rate. "
            "Consider sending an additional reminder before the visit."
        )

    if "No" in sms_pattern.index and "Yes" in sms_pattern.index:
        no_sms = sms_pattern.loc["No", "No_Show_Rate"]
        with_sms = sms_pattern.loc["Yes", "No_Show_Rate"]

        if no_sms > with_sms:
            recommendations.append(
                f"**SMS reminders:** Appointments without SMS have a "
                f"{no_sms:.1f}% no-show rate, compared with "
                f"{with_sms:.1f}% for appointments with SMS. "
                "Continue reminders and evaluate their effectiveness."
            )

    recommendations.append(
        "**Scheduling:** Consider a small pilot of alternative "
        "time slots in high-risk periods. Compare attendance rates "
        "before making permanent changes."
    )

    for i, recommendation in enumerate(recommendations, 1):
        st.markdown(f"{i}. {recommendation}")

else:
    st.info("Not enough no-show records to generate recommendations.")

# ---------------- SMS REMINDER TEMPLATES ----------------

st.divider()
st.header("📱 SMS Reminder Templates")

templates = [
    "Reminder: Your hospital appointment is scheduled for tomorrow. Please arrive on time. Reply to confirm or reschedule.",
    "Your appointment is coming up! We look forward to seeing you. Contact us if you need to change your appointment.",
    "Friendly reminder: Your hospital visit is scheduled for tomorrow. Please attend or inform us if you cannot make it."
]

for i, message in enumerate(templates, 1):

    st.markdown(f"**Template {i}**")

    st.code(message, language=None)

    char_count = len(message)

    st.caption(f"Character count: {char_count}/160")

    if char_count < 160:
        st.success("Within SMS character limit")

    st.button(
        f"Copy Template {i}",
        key=f"copy_{i}",
        on_click=None
    )

# ---------------- GROQ AI SUMMARY ----------------

st.divider()
st.header("🤖 AI-Powered Summary")

api_key = os.getenv("GROQ_API_KEY")

if st.button("✨ Generate AI Summary", type="primary"):

    if not api_key:
        st.error("GROQ_API_KEY not found. Check your .env file.")

    else:

        with st.spinner("AI is analyzing appointment data..."):

            try:

                client = Groq(api_key=api_key)

                summary_data = {
                    "total_appointments": total,
                    "no_shows": no_show_count,
                    "no_show_rate": round(no_show_rate, 2),
                    "department_patterns": dept_pattern.round(2).to_dict()
                    if no_show_count else {},
                    "time_slot_patterns": slot_pattern.round(2).to_dict()
                    if no_show_count else {},
                    "booking_lead_patterns": lead_pattern.round(2).to_dict()
                    if no_show_count else {},
                    "sms_patterns": sms_pattern.round(2).to_dict()
                    if no_show_count else {},
                    "heatmap": heat_data.round(2).to_dict()
                }

                prompt = f"""
                You are a healthcare appointment data analyst.

                Analyze the following synthetic appointment dataset:

                {json.dumps(summary_data, default=str)}

                Write a clear report with these sections:

                1. Overall No-Show Situation
                2. Top No-Show Patterns
                3. Weekday and Time Slot Insights
                4. SMS Reminder Insights
                5. Operational Recommendations

                Requirements:
                - Use simple, plain English.
                - Mention actual percentages and figures.
                - Identify high-risk departments and time slots.
                - Suggest practical scheduling improvements.
                - Avoid claiming that SMS causes better attendance.
                - Do not invent information.
                - Mention when a category has insufficient data.
                - Clearly state that the dataset is synthetic.
                """

                response = client.chat.completions.create(
                    model=os.getenv(
                        "GROQ_MODEL",
                        "llama-3.3-70b-versatile"
                    ),
                    messages=[
                        {
                            "role": "system",
                            "content": "You are an expert healthcare data analyst."
                        },
                        {
                            "role": "user",
                            "content": prompt
                        }
                    ],
                    temperature=0.3,
                    max_tokens=1200
                )

                ai_summary = response.choices[0].message.content

                st.session_state["ai_summary"] = ai_summary

            except Exception as e:
                st.error(f"AI analysis failed: {e}")

if "ai_summary" in st.session_state:
    st.markdown("### 📋 AI Analysis Report")
    st.markdown(st.session_state["ai_summary"])

    st.download_button(
        "⬇️ Download AI Summary",
        data=st.session_state["ai_summary"],
        file_name="appointment_ai_summary.txt",
        mime="text/plain"
    )

# ---------------- DATA PREVIEW ----------------

st.divider()
st.header("📄 Dataset Preview")

st.dataframe(filtered_df, use_container_width=True)

st.download_button(
    "⬇️ Download Filtered Dataset",
    data=filtered_df.to_csv(index=False).encode("utf-8"),
    file_name="filtered_appointments.csv",
    mime="text/csv"
)

st.success("Appointment No-Show Analytics Dashboard Loaded Successfully!")
