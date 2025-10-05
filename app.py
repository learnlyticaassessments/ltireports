# app.py
import io
import re
import os
import datetime as dt
from zoneinfo import ZoneInfo

import streamlit as st
import pandas as pd
import boto3
from botocore.config import Config
from botocore.exceptions import ClientError

# ====== PAGE CONFIG ======
st.set_page_config(page_title="S3 Submissions → Attempts CSV", page_icon="📦", layout="wide")
IST = ZoneInfo("Asia/Kolkata")

DEFAULT_BUCKET_1 = "ltisubmissions2"   # submissions/<Student_YYYYMMDDThhmmss>/<qXXX>/test_report.log
DEFAULT_BUCKET_2 = "ltisubmissions"    # <Student_YYYYMMDDThhmmss>/<qXXX>/test_report.log

st.title("📦 S3 Student Attempts → CSV")
st.caption("Pick a date, filter questions, choose latest-only views, and export attempts + per-student summary.")

# ====== SIDEBAR ======
with st.sidebar:
    st.header("AWS & Source Settings")
    use_env = st.toggle("Use existing AWS credentials (env/profile/role)", value=True)
    region = st.text_input("AWS Region", value=os.getenv("AWS_REGION") or os.getenv("AWS_DEFAULT_REGION") or "ap-south-1")
    aws_access_key_id = aws_secret_access_key = aws_session_token = None
    if not use_env:
        aws_access_key_id = st.text_input("AWS Access Key ID", type="default")
        aws_secret_access_key = st.text_input("AWS Secret Access Key", type="password")
        aws_session_token = st.text_input("AWS Session Token (optional)", type="password")

    st.divider()
    bucket1 = st.text_input("Bucket #1 (with 'submissions/' prefix)", value=DEFAULT_BUCKET_1)
    bucket2 = st.text_input("Bucket #2 (no 'submissions/' prefix)", value=DEFAULT_BUCKET_2)

    st.divider()
    selected_date = st.date_input("Pick date (IST)", value=dt.datetime.now(tz=IST).date())
    name_contains = st.text_input("Optional: Filter student name contains", value="")

    st.divider()
    st.subheader("Question filters & view")
    if "available_questions" not in st.session_state:
        st.session_state.available_questions = []

    refresh_q_btn = st.button("🔁 Refresh questions for selected date", help="Scans buckets quickly to list available questions.")
    question_multiselect = st.multiselect(
        "Filter by questions (blank = All)",
        options=st.session_state.available_questions,
        default=st.session_state.available_questions,
    )

    # Latest-only options (mutually exclusive)
    latest_only_per_student_question = st.checkbox("Latest attempt per student & question (for the day)", value=False)
    latest_only_per_student_any = st.checkbox("Latest attempt per student (any question) for the day", value=False)

    if latest_only_per_student_question and latest_only_per_student_any:
        st.warning("Both latest-only modes are selected. The app will prefer **Latest per student (any question)**.")

    order_dir = st.radio("Attempt order", options=["Newest first", "Oldest first"], index=0, horizontal=True)

    st.divider()
    scan_btn = st.button("🔎 Scan & Build Table")

# ====== HELPERS ======
def make_s3_client():
    cfg = Config(retries={"max_attempts": 10, "mode": "standard"})
    if use_env:
        return boto3.client("s3", region_name=region, config=cfg)
    return boto3.client(
        "s3",
        region_name=region,
        aws_access_key_id=aws_access_key_id or None,
        aws_secret_access_key=aws_secret_access_key or None,
        aws_session_token=aws_session_token or None,
        config=cfg,
    )

NAME_TS_RE = re.compile(r"^(?P<name>.+)_(?P<ts>\d{8}T\d{6})$")

def parse_student_dir(segment: str):
    """
    'Name_YYYYMMDDThhmmss' -> (name, date(IST), time(IST), local_dt, sortable_ts)
    """
    m = NAME_TS_RE.match(segment)
    if not m:
        return None
    name = m.group("name")
    ts_str = m.group("ts")
    try:
        dt_naive = dt.datetime.strptime(ts_str, "%Y%m%dT%H%M%S")
        local_dt = dt_naive.replace(tzinfo=IST)
        return name, local_dt.date(), local_dt.time(), local_dt, ts_str
    except Exception:
        return None

def parse_test_report(content: str):
    tot_pass = re.search(r"Total\s*Passed\s*:\s*(\d+)", content, flags=re.IGNORECASE)
    tot_fail = re.search(r"Total\s*Failed\s*:\s*(\d+)", content, flags=re.IGNORECASE)
    if tot_pass and tot_fail:
        try:
            return int(tot_pass.group(1)), int(tot_fail.group(1))
        except Exception:
            pass
    pass_lines = re.findall(r"^\s*\[PASS\]", content, flags=re.IGNORECASE | re.MULTILINE)
    fail_lines = re.findall(r"^\s*\[FAIL\]", content, flags=re.IGNORECASE | re.MULTILINE)
    if pass_lines or fail_lines:
        return len(pass_lines), len(fail_lines)
    p = f = 0
    for line in content.splitlines():
        L = line.lower()
        if " pass" in L or L.startswith("pass"):
            p += 1
        if " fail" in L or L.startswith("fail"):
            f += 1
    return p, f

def read_object_text(s3, bucket: str, key: str) -> str | None:
    try:
        obj = s3.get_object(Bucket=bucket, Key=key)
        data = obj["Body"].read()
        try:
            return data.decode("utf-8")
        except UnicodeDecodeError:
            return data.decode("latin-1", errors="ignore")
    except ClientError as e:
        st.warning(f"Could not read s3://{bucket}/{key} — {e.response['Error'].get('Message','Error')}")
        return None

def list_candidate_keys_bucket1(s3, bucket: str):
    # submissions/<studentdir>/<question>/test_report.log
    paginator = s3.get_paginator("list_objects_v2")
    kwargs = {"Bucket": bucket, "Prefix": "submissions/"}
    for page in paginator.paginate(**kwargs):
        for obj in page.get("Contents", []):
            key = obj["Key"]
            if key.endswith("test_report.log"):
                parts = key.strip("/").split("/")
                if len(parts) == 4:
                    yield key

def list_candidate_keys_bucket2(s3, bucket: str):
    # <studentdir>/<question>/test_report.log
    paginator = s3.get_paginator("list_objects_v2")
    kwargs = {"Bucket": bucket}
    for page in paginator.paginate(**kwargs):
        for obj in page.get("Contents", []):
            key = obj["Key"]
            if key.endswith("test_report.log"):
                parts = key.strip("/").split("/")
                if len(parts) == 3:
                    yield key

def key_to_meta_bucket1(key: str, date_ist: dt.date, name_contains: str):
    parts = key.strip("/").split("/")
    _, studentdir, q, _ = parts
    if name_contains and name_contains.lower() not in studentdir.lower():
        return None
    parsed = parse_student_dir(studentdir)
    if not parsed:
        return None
    name, d, t, local_dt, ts_str = parsed
    if d != date_ist:
        return None
    return dict(student_name=name, date=d, time=t, dt_obj=local_dt, dt_str=ts_str, question=q)

def key_to_meta_bucket2(key: str, date_ist: dt.date, name_contains: str):
    parts = key.strip("/").split("/")
    studentdir, q, _ = parts
    if name_contains and name_contains.lower() not in studentdir.lower():
        return None
    parsed = parse_student_dir(studentdir)
    if not parsed:
        return None
    name, d, t, local_dt, ts_str = parsed
    if d != date_ist:
        return None
    return dict(student_name=name, date=d, time=t, dt_obj=local_dt, dt_str=ts_str, question=q)

def build_row(s3, bucket: str, key: str, meta: dict):
    content = read_object_text(s3, bucket, key)
    if content is None:
        return None
    p, f = parse_test_report(content)
    return {
        "student_name": meta["student_name"],
        "date": meta["date"].isoformat(),
        "time": meta["time"].strftime("%H:%M:%S"),
        "question": meta["question"],
        "pass_count": p,
        "fail_count": f,
        "bucket": bucket,
        "s3_key": key,
        "attempt_ts": meta["dt_str"],     # label YYYYMMDDThhmmss
        "attempt_dt": meta["dt_obj"],     # datetime for ordering
    }

def discover_questions_for_date(s3, bucket1, bucket2, date_ist, name_contains):
    qs = set()
    if bucket1.strip():
        try:
            for key in list_candidate_keys_bucket1(s3, bucket1.strip()):
                meta = key_to_meta_bucket1(key, date_ist, name_contains)
                if meta:
                    qs.add(meta["question"])
        except ClientError:
            pass
    if bucket2.strip():
        try:
            for key in list_candidate_keys_bucket2(s3, bucket2.strip()):
                meta = key_to_meta_bucket2(key, date_ist, name_contains)
                if meta:
                    qs.add(meta["question"])
        except ClientError:
            pass
    return sorted(qs)

def collect_rows(s3, bucket1, bucket2, date_ist, name_contains, questions_filter, latest_per_stu_q, latest_per_stu_any, order_dir):
    rows = []

    def q_ok(q):
        return (not questions_filter) or (q in questions_filter)

    if bucket1.strip():
        try:
            for key in list_candidate_keys_bucket1(s3, bucket1.strip()):
                meta = key_to_meta_bucket1(key, date_ist, name_contains)
                if meta and q_ok(meta["question"]):
                    r = build_row(s3, bucket1.strip(), key, meta)
                    if r: rows.append(r)
        except ClientError as e:
            st.error(f"Error listing {bucket1}: {e.response['Error'].get('Message','Error')}")

    if bucket2.strip():
        try:
            for key in list_candidate_keys_bucket2(s3, bucket2.strip()):
                meta = key_to_meta_bucket2(key, date_ist, name_contains)
                if meta and q_ok(meta["question"]):
                    r = build_row(s3, bucket2.strip(), key, meta)
                    if r: rows.append(r)
        except ClientError as e:
            st.error(f"Error listing {bucket2}: {e.response['Error'].get('Message','Error')}")

    if not rows:
        return pd.DataFrame(), pd.DataFrame()

    df = pd.DataFrame(rows)

    # chronology
    ascending = (order_dir == "Oldest first")
    df = df.sort_values(by=["student_name", "question", "attempt_dt"], ascending=[True, True, ascending])

    # latest-only selection (mutual preference: per-student ANY overrides per-student & question)
    if latest_per_stu_any:
        keep_idx = (
            df.sort_values(by=["student_name", "attempt_dt"], ascending=[True, False])
              .groupby(["student_name"], as_index=False)
              .head(1)
              .index
        )
        df_latest = df.loc[keep_idx].sort_values(by=["student_name", "attempt_dt"], ascending=[True, ascending])
    elif latest_per_stu_q:
        keep_idx = (
            df.sort_values(by=["student_name", "question", "attempt_dt"], ascending=[True, True, False])
              .groupby(["student_name", "question"], as_index=False)
              .head(1)
              .index
        )
        df_latest = df.loc[keep_idx].sort_values(by=["student_name", "question", "attempt_dt"], ascending=[True, True, ascending])
    else:
        df_latest = df.copy()

    # per-student summary (based on whatever rows are visible after filters, but BEFORE latest-only reduction is fine too)
    # Here we compute summary on the *full filtered df* (pre-latest), so you see totals across all attempts for the date/filters.
    summary_src = df.copy()
    agg = summary_src.groupby("student_name").agg(
        total_attempts=("s3_key", "count"),
        unique_questions=("question", "nunique"),
        total_pass=("pass_count", "sum"),
        total_fail=("fail_count", "sum"),
        latest_dt=("attempt_dt", "max")
    ).reset_index()

    # Get latest attempt row per student to annotate latest question & pass/fail
    latest_rows = (
        summary_src.sort_values(by=["student_name", "attempt_dt"], ascending=[True, False])
                   .groupby("student_name", as_index=False)
                   .head(1)[["student_name", "question", "date", "time", "pass_count", "fail_count", "attempt_ts"]]
                   .rename(columns={
                       "question": "latest_question",
                       "date": "latest_date",
                       "time": "latest_time",
                       "pass_count": "latest_pass",
                       "fail_count": "latest_fail",
                       "attempt_ts": "latest_attempt_label"
                   })
    )
    summary = pd.merge(agg, latest_rows, on="student_name", how="left")
    summary = summary.sort_values(by=["student_name"]).reset_index(drop=True)

    # pretty
    attempts_table = (df_latest[[
        "student_name", "date", "time", "question", "pass_count", "fail_count", "bucket", "s3_key", "attempt_ts"
    ]].rename(columns={"attempt_ts": "attempt_label"})).reset_index(drop=True)

    return attempts_table, summary

# ====== QUESTION DISCOVERY ======
if refresh_q_btn:
    s3 = make_s3_client()
    with st.spinner("Discovering questions for selected date…"):
        st.session_state.available_questions = discover_questions_for_date(
            s3, bucket1, bucket2, selected_date, name_contains
        )
    st.success(f"Found {len(st.session_state.available_questions)} question(s) for {selected_date.isoformat()}.")

# ====== SCAN ======
if scan_btn:
    s3 = make_s3_client()
    # Resolve mutually-exclusive latest toggles
    use_latest_any = bool(latest_only_per_student_any)
    use_latest_per_q = bool(latest_only_per_student_question and not use_latest_any)

    with st.spinner("Scanning S3 buckets and parsing logs…"):
        attempts_df, summary_df = collect_rows(
            s3=s3,
            bucket1=bucket1,
            bucket2=bucket2,
            date_ist=selected_date,
            name_contains=name_contains.strip(),
            questions_filter=question_multiselect,  # [] means all
            latest_per_stu_q=use_latest_per_q,
            latest_per_stu_any=use_latest_any,
            order_dir=order_dir,
        )

    if attempts_df.empty:
        st.warning("No attempts found for the chosen date/filters.")
    else:
        st.success(f"Found {len(attempts_df)} row(s).")
        st.subheader("Attempts")
        st.dataframe(attempts_df, use_container_width=True)

        csv_bytes = attempts_df.to_csv(index=False).encode("utf-8")
        st.download_button(
            "⬇️ Download Attempts CSV",
            data=csv_bytes,
            file_name=f"attempts_{selected_date.isoformat()}{'_latest_any' if use_latest_any else ('_latest_per_q' if use_latest_per_q else '')}.csv",
            mime="text/csv",
        )

        c1, c2, c3, c4 = st.columns(4)
        with c1: st.metric("Unique Students", attempts_df["student_name"].nunique())
        with c2: st.metric("Questions", attempts_df["question"].nunique())
        with c3: st.metric("Total Passed", int(attempts_df["pass_count"].sum()))
        with c4: st.metric("Total Failed", int(attempts_df["fail_count"].sum()))

        st.divider()
        st.subheader("Per-Student Summary (for the day & filters)")
        st.dataframe(summary_df, use_container_width=True)
        sum_bytes = summary_df.to_csv(index=False).encode("utf-8")
        st.download_button(
            "⬇️ Download Summary CSV",
            data=sum_bytes,
            file_name=f"summary_{selected_date.isoformat()}.csv",
            mime="text/csv",
        )

# ====== HELP ======
with st.expander("Help & Notes"):
    st.markdown("""
- **Date is IST** and parsed from folder name like `Name_YYYYMMDDThhmmss`.
- Click **Refresh questions** after picking date & filters to populate the multiselect.
- **Latest per student (any question)** overrides **Latest per student & question** if both are checked.
- **Attempts** table respects your latest-only choice and ordering.
- **Per-Student Summary** shows totals across all attempts (for the selected date & filters), plus latest attempt details.
- S3 patterns:
  - Bucket #1: `submissions/<Student_YYYYMMDDThhmmss>/<qXXX>/test_report.log`
  - Bucket #2: `<Student_YYYYMMDDThhmmss>/<qXXX>/test_report.log`
- IAM: `s3:ListBucket` and `s3:GetObject` on both buckets/paths.
""")
