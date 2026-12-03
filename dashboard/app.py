from __future__ import annotations

import pandas as pd
import streamlit as st

from api_client import APIError, CCPPApiClient

st.set_page_config(page_title="CCPP Digital Twin", page_icon="#", layout="wide")

api=CCPPApiClient.from_env()

PARAMETER_BOUNDS = {
    "AT": (1.0, 45.0),
    "V": (20.0, 90.0),
    "AP": (980.0, 1050.0),
    "RH": (10.0, 105.0),
}

def show_api_error(exc:APIError)->None:
    st.error(str(exc))

def telemetry_form(prefix:str)->dict[str, float]:
    """Render telemetry fields matching the Phase 4 Pydantic contract."""

    col1, col2=st.columns(2)
    with col1:
        at=st.number_input("AT — دمای محیط (°C)", min_value=1.0, max_value=45.0, value=15.0, step=0.1, key=f"{prefix}_at",)

        v = st.number_input("V — خلأ خروجی (cm Hg)", min_value=20.0, max_value=90.0, value=40.0, step=0.1, key=f"{prefix}_v",)

    with col2:
        ap = st.number_input("AP—فشار محیط (mbar)", min_value=980.0, max_value=1050.0, value=1013.25, step=0.1, key=f"{prefix}_ap",)
        rh = st.number_input("RH — رطوبت نسبی (%)", min_value=10.0, max_value=105.0, value=60.0,
            step=0.1, key=f"{prefix}_rh",)

    return {"AT": float(at), "V": float(v), "AP": float(ap), "RH": float(rh)}

def render_overview()-> None:
    st.title("نمای کلی دوقلوی دیجیتال نیروگاه")
    st.caption( "این صفحه برای پایش و پشتیبانی تصمیم است؛ " "برای کنترل مستقیم تجهیزات نیروگاه استفاده نشود.")

    if st.button("بررسی مجدد سلامت سرویس"):
        st.rerun()
    try:
        health=api.health()
    except APIError as exc:
        show_api_error(exc)
        st.warning("وضعیت سرویس نامشخص است؛ اتصال به API بررسی شود.")
        return

    status_value=health.get("status", "UNKNOWN")
    model_loaded=bool(health.get("model_loaded", False))

    c1,c2,c3=st.columns(3)
    c1.metric("وضعیت سرویس", status_value)
    c2.metric("مدل بارگذاری شده", "بله" if model_loaded else "خیر")
    c3.metric("نسخه سرویس", health.get("version", "نامشخص"))

    st.write("**نام سرویس:**", health.get("service_name", "نامشخص"))
    st.write("**وضعیت موتور دوقلوی دیجیتال:**", health.get("digital_twin_engine", "نامشخص"),)

    if status_value != "HEALTHY" or not model_loaded:
        st.warning("سرویس آماده تحلیل نیست؛ وضعیت API و بارگذاری مدل را بررسی کنید.")

def render_predict() -> None:
    st.title("پیش‌بینی توان مورد انتظار")
    st.write("مقادیر شرایط عملیاتی را وارد کنید؛ درخواست به API فاز ۴ ارسال می‌شود.")

    with st.form("predict_form"):
        telemetry=telemetry_form("predict")
        submitted=st.form_submit_button("محاسبه توان مورد انتظار")


    if submitted:
        try:
            result=api.predict(telemetry)
            st.session_state["last_prediction"]={"telemetry": telemetry, "result": result,}

        except APIError as exc:
            show_api_error(exc)

    saved=st.session_state.get("last_prediction")

    if saved:
        result=saved["result"]
    
        st.metric("توان مورد انتظار (MW)", f'{result.get("expected_pe_mw", float("nan")):.3f}',)

        st.write("وضعیت:", result.get("status", "نامشخص"))
        warnings = result.get("warnings") or []
        if warnings:
            st.warning("هشدارهای فیزیکی: " + "؛ ".join(map(str, warnings)))

def render_diagnosis() -> None:
    st.title("عیب‌یابی عملکرد")
    st.write("این تحلیل اختلاف توان واقعی SCADA با توان مورد انتظار مدل را گزارش می‌کند.")

    with st.form("diagnose_form"):
        telemetry = telemetry_form("diagnose")
        actual_pe = st.number_input("توان واقعی اندازه‌گیری‌شده (MW)", min_value=350.0, max_value=550.0, value=440.0, step=0.1,
            key="diagnose_actual_pe",)
        submitted = st.form_submit_button("اجرای عیب‌یابی")

    if submitted:
        payload = {
            "telemetry": telemetry,
            "actual_pe_mw": float(actual_pe),
        }
        try:
            result = api.diagnose(payload)
            st.session_state["last_diagnosis"] = {
                "payload": payload,
                "result": result,
            }
        except APIError as exc:
            show_api_error(exc)

    saved = st.session_state.get("last_diagnosis")
    if saved:
        result = saved["result"]
        c1, c2, c3 = st.columns(3)
        c1.metric("توان واقعی (MW)", f'{result.get("actual_pe_mw", 0):.2f}')
        c2.metric("توان مورد انتظار (MW)", f'{result.get("expected_pe_mw", 0):.2f}')
        c3.metric("شکاف عملکرد (MW)", f'{result.get("performance_gap_mw", 0):.2f}')

        st.subheader(f'شدت وضعیت: {result.get("severity", "نامشخص")}')
        st.write("**وضعیت:**", result.get("status", "نامشخص"))
        st.info(result.get("recommendation", "توصیه‌ای در پاسخ API موجود نیست."))

    
def parse_sweep_values(raw: str, parameter: str) -> list[float]:
    try:
        values = [float(item.strip()) for item in raw.split(",") if item.strip()]
    except ValueError as exc:
        raise ValueError("مقادیر باید عددی و با ویرگول از هم جدا باشند.") from exc

    if not 2 <= len(values) <= 20:
        raise ValueError("تعداد مقادیر باید بین ۲ تا ۲۰ باشد.")

    low, high = PARAMETER_BOUNDS[parameter]
    if any(value < low or value > high for value in values):
        raise ValueError(f"مقادیر {parameter} باید در بازه {low} تا {high} باشند.")

    return values


def render_what_if() -> None:
    st.title("شبیه‌سازی What-if")
    st.write("یک پارامتر را تغییر دهید و پاسخ پیش‌بینی‌شده مدل را بررسی کنید.")

    with st.form("what_if_form"):
        base_telemetry = telemetry_form("whatif")
        parameter = st.selectbox(
            "پارامتر متغیر",
            options=["AT", "V", "AP", "RH"],
        )
        raw_values = st.text_input(
            "مقادیر برای آزمون",
            value="10, 15, 20",
            help="۲ تا ۲۰ مقدار، با ویرگول جدا شوند.",
        )
        submitted = st.form_submit_button("اجرای شبیه‌سازی")

    if submitted:
        try:
            values = parse_sweep_values(raw_values, parameter)
            payload = {
                "base_telemetry": base_telemetry,
                "param_to_vary": parameter,
                "values_to_test": values,
            }
            result = api.simulate(payload)
            st.session_state["last_what_if"] = result
        except ValueError as exc:
            st.error(str(exc))
        except APIError as exc:
            show_api_error(exc)

    result = st.session_state.get("last_what_if")
    if result:
        rows = result.get("simulation_results", [])
        if rows:
            df = pd.DataFrame(rows)
            st.line_chart(
                df.set_index("varied_value")["predicted_pe_mw"],
                y_label="توان پیش‌بینی‌شده (MW)",
            )
            st.dataframe(df, use_container_width=True, hide_index=True)


def render_sensitivity() -> None:
    st.title("تحلیل حساسیت محلی")
    st.caption(
        "مقادیر حساسیت مشتق محلی در نقطه کاری فعلی هستند؛ "
        "آن‌ها را بدون توجه به دامنه و عدم‌قطعیت مدل تعمیم ندهید."
    )

    with st.form("sensitivity_form"):
        telemetry = telemetry_form("sensitivity")
        submitted = st.form_submit_button("محاسبه حساسیت")

    if submitted:
        try:
            result = api.sensitivity(telemetry)
            st.session_state["last_sensitivity"] = result
        except APIError as exc:
            show_api_error(exc)

    result = st.session_state.get("last_sensitivity")
    if result:
        sensitivities = result.get("sensitivities", {})
        if sensitivities:
            df = pd.DataFrame(
                [
                    {"پارامتر": key, "ضریب حساسیت": value}
                    for key, value in sensitivities.items()
                ]
            )
            st.bar_chart(df.set_index("پارامتر")["ضریب حساسیت"])
            st.dataframe(df, use_container_width=True, hide_index=True)
        else:
            st.info("داده‌ای برای حساسیت در پاسخ API دریافت نشد.")


def render_batch() -> None:
    st.title("پیش‌بینی دسته‌ای از CSV")
    st.write("CSV باید ستون‌های `AT`, `V`, `AP`, `RH` را داشته باشد؛ حداکثر ۵۰۰ ردیف.")

    uploaded = st.file_uploader("انتخاب فایل CSV", type=["csv"])

    if uploaded is None:
        return

    try:
        df = pd.read_csv(uploaded)
    except Exception:
        st.error("فایل CSV قابل خواندن نیست.")
        return

    required = ["AT", "V", "AP", "RH"]
    if not set(required).issubset(df.columns):
        st.error("ستون‌های لازم: AT, V, AP, RH")
        return

    df = df[required].copy()

    if not 1 <= len(df) <= 500:
        st.error("تعداد ردیف‌ها باید بین ۱ تا ۵۰۰ باشد.")
        return

    for column in required:
        df[column] = pd.to_numeric(df[column], errors="coerce")

    if df[required].isna().any().any():
        st.error("CSV دارای مقدار خالی یا غیرعددی است.")
        return

    st.write("پیش‌نمایش داده‌ها:")
    st.dataframe(df.head(10), use_container_width=True, hide_index=True)

    if st.button("ارسال برای پیش‌بینی دسته‌ای"):
        records = [
            {key: float(value) for key, value in record.items()}
            for record in df.to_dict(orient="records")
        ]
        try:
            result = api.predict_batch(records)
            predictions = result.get("predictions_mw", [])

            if len(predictions) != len(df):
                st.error("تعداد پیش‌بینی‌های برگشتی با تعداد ردیف‌های ورودی برابر نیست.")
                return

            output = df.copy()
            output["predicted_pe_mw"] = predictions
            st.metric("تعداد رکورد", result.get("total_records", len(predictions)))
            st.metric(
                "زمان پردازش API (ms)",
                result.get("processing_time_ms", "نامشخص"),
            )
            st.dataframe(output, use_container_width=True, hide_index=True)

        except APIError as exc:
            show_api_error(exc)


st.sidebar.title("CCPP Digital Twin")
page = st.sidebar.radio(
    "صفحه",
    [
        "نمای کلی",
        "پیش‌بینی",
        "عیب‌یابی",
        "What-if",
        "حساسیت",
        "پیش‌بینی دسته‌ای",
    ],
)

if page == "نمای کلی":
    render_overview()
elif page == "پیش‌بینی":
    render_predict()
elif page == "عیب‌یابی":
    render_diagnosis()
elif page == "What-if":
    render_what_if()
elif page == "حساسیت":
    render_sensitivity()
elif page == "پیش‌بینی دسته‌ای":
    render_batch()
        
    
    











    
        
