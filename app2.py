# app.py
import io
import re
import os
import datetime as dt
from collections import Counter
from zoneinfo import ZoneInfo

import streamlit as st
import pandas as pd
import boto3
from botocore.config import Config
from botocore.exceptions import ClientError

# ---- PDF (ReportLab) ----
from reportlab.lib.pagesizes import A4
from reportlab.lib import colors
from reportlab.lib.styles import getSampleStyleSheet
from reportlab.lib.units import cm
from reportlab.lib.utils import ImageReader
from reportlab.pdfgen import canvas
from reportlab.platypus import (
    SimpleDocTemplate, Paragraph, Spacer, Table, TableStyle, PageBreak, Image
)

st.set_page_config(page_title="LTI Reporter", layout="wide")

# ===================== CONFIG =====================
DEFAULT_BUCKET_1 = ""
DEFAULT_BUCKET_2 = ""

# ===================== TIME ZONE =====================
IST = ZoneInfo("Asia/Kolkata")

# ===================== AWS =====================o import ZoneInfo

import streamlit as st
import pandas as pd
import boto3
from botocore.config import Config
from botocore.exceptions import ClientError

# ---- PDF (ReportLab) ----
from reportlab.lib.pagesizes import A4
from reportlab.lib import colors
from reportlab.lib.styles import getSampleStyleSheet
from reportlab.lib.units import cm
from reportlab.lib.utils import ImageReader
from reportlab.pdfgen import canvas
from reportlab.platypus import (
    SimpleDocTemplate, Paragraph, Spacer, Table, TableStyle, PageBreak, Image
)

# ===================== PAGE / THEME CONFIG =====================
st.set_page_config(page_title="S3 Submissions → Attempts + Insights", page_icon="📦", layout="wide")
IST = ZoneInfo("Asia/Kolkata")

DEFAULT_BUCKET_1 = "ltisubmissions2"   # submissions/<Student_YYYYMMDDThhmmss>/<qXXX>/test_report.log
DEFAULT_BUCKET_2 = "ltisubmissions"    # <Student_YYYYMMDDThhmmss>/<qXXX>/test_report.log

# Purple theme used in PDFs
THEME = {
    "primary": colors.HexColor("#6C2BD9"),       # purple-700
    "primary_light": colors.HexColor("#EDE9FE"), # purple-100
    "text_dark": colors.HexColor("#1F2937"),
    "muted": colors.HexColor("#6B7280")
}

# Optional logo bytes stored in session for PDF header
if "pdf_logo_bytes" not in st.session_state:
    st.session_state.pdf_logo_bytes = None

st.title("� Student Performance Analytics Dashboard")
st.caption("Analyze student coding submissions, track performance trends, and generate actionable insights for better learning outcomes.")

# ===================== SIDEBAR =====================
with st.sidebar:
    st.header("⚙️ Configuration")
    use_env = st.toggle("Use existing AWS credentials (env/profile/role)", value=True)
    region = st.text_input("AWS Region", value=os.getenv("AWS_REGION") or os.getenv("AWS_DEFAULT_REGION") or "ap-south-1")
    aws_access_key_id = aws_secret_access_key = aws_session_token = None
    if not use_env:
        aws_access_key_id = st.text_input("AWS Access Key ID", type="default")
        aws_secret_access_key = st.text_input("AWS Secret Access Key", type="password")
        aws_session_token = st.text_input("AWS Session Token (optional)", type="password")

    st.divider()
    bucket1 = st.text_input("📁 Primary Submissions Bucket", value=DEFAULT_BUCKET_1, help="Bucket containing student submissions with 'submissions/' prefix")
    bucket2 = st.text_input("📁 Secondary Submissions Bucket", value=DEFAULT_BUCKET_2, help="Alternative bucket format without 'submissions/' prefix")

    st.divider()
    # Date range default = current date (IST)
    today_ist = dt.datetime.now(tz=IST).date()
    date_range = st.date_input("📅 Analysis Period", value=(today_ist, today_ist), help="Select date range for performance analysis")
    if isinstance(date_range, tuple):
        date_min, date_max = date_range
    else:
        date_min = date_max = date_range
    name_contains = st.text_input("👤 Filter by Student Name", value="", help="Optional: Enter part of student name to filter results")

    st.divider()
    st.subheader("🎯 Analysis Filters")
    if "available_questions" not in st.session_state:
        st.session_state.available_questions = []

    refresh_q_btn = st.button("� Refresh Available Questions", help="Scan to find all questions in the selected date range")
    question_multiselect = st.multiselect(
        "📝 Questions to Analyze",
        options=st.session_state.available_questions,
        default=st.session_state.available_questions,
        help="Select specific questions to focus analysis on (leave empty for all questions)"
    )

    # Latest-only options with priority
    latest_only_per_student_question = st.checkbox("📊 Show only latest attempt per student per question", value=False, help="Focus on most recent submission for each question")
    latest_only_per_student_any = st.checkbox("🎯 Show only latest attempt per student (any question)", value=False, help="Show only the most recent submission regardless of question")
    latest_pass_only_per_student = st.checkbox("✅ Show only latest successful submission per student", value=False, help="Focus on the most recent passing attempt (all tests passed)")

    if sum([latest_only_per_student_question, latest_only_per_student_any, latest_pass_only_per_student]) > 1:
        st.info("📋 Filter Priority: Latest Success > Latest Overall > Latest per Question")

    order_dir = st.radio("📅 Display Order", options=["Newest first", "Oldest first"], index=0, horizontal=True, help="Choose how to sort the submission timeline")

    st.divider()
    scan_btn = st.button("� Scan & Analyze", type="primary")

    scan_btn = st.button("🔍 Scan & Analyze", type="primary")

# Auto-load data for current date on startup
if 'auto_loaded' not in st.session_state:
    st.session_state.auto_loaded = True
    scan_btn = True

# Check if scan parameters have changed and clear data if needed
current_params = {
    'date_min': date_min,
    'date_max': date_max,
    'bucket1': bucket1,
    'bucket2': bucket2,
    'name_contains': name_contains.strip()
}

if 'last_scan_params' in st.session_state:
    if st.session_state.last_scan_params != current_params:
        # Parameters changed, clear old data
        st.session_state.attempts_df = pd.DataFrame()
        st.session_state.cases_df = pd.DataFrame()
        st.session_state.available_questions = []

st.session_state.last_scan_params = current_params

# ===================== AWS =====================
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

# ===================== PARSERS =====================
NAME_TS_RE = re.compile(r"^(?P<name>.+)_(?P<ts>\d{8}T\d{6})$")
LINE_CASE_RE = re.compile(
    r"^\s*\[(?P<status>PASS|PASSED|FAIL|FAILED)\]\s*(?P<emoji>[✅❌])?\s*(?P<visibility>Visible|Hidden)\s*Test\s*Case\s*(?P<index>\d+)\s*(?:Passed|Failed)\s*:\s*(?P<title>.+?)\s*$",
    flags=re.IGNORECASE
)
LINE_LOOSE_RE = re.compile(
    r"^\s*\[(?P<status>PASS|PASSED|FAIL|FAILED)\].*?(?P<visibility>Visible|Hidden).*?:\s*(?P<title>.+?)\s*$",
    flags=re.IGNORECASE
)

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

def parse_test_report_cases(content: str):
    """
    Extract case rows from log lines like:
    [PASSED]✅ Visible Test Case 1 Passed: Register Laptops 50
    """
    rows = []
    for line in content.splitlines():
        m = LINE_CASE_RE.match(line) or LINE_LOOSE_RE.match(line)
        if not m:
            continue
        status_raw = m.group("status").upper()
        status = "PASS" if "PASS" in status_raw else "FAIL"
        vis = (m.group("visibility") or "").capitalize()
        try:
            idx = m.group("index")
            idx_num = int(idx) if idx and str(idx).isdigit() else None
        except IndexError:
            # LINE_LOOSE_RE doesn't have an "index" group
            idx_num = None
        title = (m.group("title") or "").strip()
        rows.append({
            "status": status,
            "visibility": vis if vis in ("Visible", "Hidden") else "Unknown",
            "case_index": idx_num,
            "case_title": title
        })
    return rows

def parse_test_report_totals(content: str):
    """
    Detect totals 'Total Passed/Failed' or count [PASS]/[FAIL] lines as fallback.
    """
    tot_pass = re.search(r"Total\s*Passed\s*:\s*(\d+)", content, flags=re.IGNORECASE)
    tot_fail = re.search(r"Total\s*Failed\s*:\s*(\d+)", content, flags=re.IGNORECASE)
    if tot_pass and tot_fail:
        try:
            return int(tot_pass.group(1)), int(tot_fail.group(1))
        except Exception:
            pass
    pass_lines = re.findall(r"^\s*\[PASS(?:ED)?\]", content, flags=re.IGNORECASE | re.MULTILINE)
    fail_lines = re.findall(r"^\s*\[FAIL(?:ED)?\]", content, flags=re.IGNORECASE | re.MULTILINE)
    if pass_lines or fail_lines:
        return len(pass_lines), len(fail_lines)
    # last resort token count
    p = f = 0
    for line in content.splitlines():
        L = line.lower()
        if " pass" in L or L.startswith("pass"):
            p += 1
        if " fail" in L or L.startswith("fail"):
            f += 1
    return p, f

# ===================== S3 LIST/READ =====================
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

def key_to_meta_bucket1(key: str, date_min: dt.date, date_max: dt.date, name_contains: str):
    parts = key.strip("/").split("/")
    _, studentdir, q, _ = parts
    if name_contains and name_contains.lower() not in studentdir.lower():
        return None
    parsed = parse_student_dir(studentdir)
    if not parsed:
        return None
    name, d, t, local_dt, ts_str = parsed
    if not (date_min <= d <= date_max):
        return None
    return dict(student_name=name, date=d, time=t, dt_obj=local_dt, dt_str=ts_str, question=q)

def key_to_meta_bucket2(key: str, date_min: dt.date, date_max: dt.date, name_contains: str):
    parts = key.strip("/").split("/")
    studentdir, q, _ = parts
    if name_contains and name_contains.lower() not in studentdir.lower():
        return None
    parsed = parse_student_dir(studentdir)
    if not parsed:
        return None
    name, d, t, local_dt, ts_str = parsed
    if not (date_min <= d <= date_max):
        return None
    return dict(student_name=name, date=d, time=t, dt_obj=local_dt, dt_str=ts_str, question=q)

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

def get_solution_key_from_test_key(test_key: str) -> str:
    """Convert test_report.log key to solution.py key"""
    # Replace test_report.log with solution.py (ensure we get the source .py file)
    solution_key = test_key.replace("test_report.log", "solution.py")
    
    # Double-check we're not accidentally getting a .pyc file
    if solution_key.endswith(".pyc"):
        solution_key = solution_key.replace(".pyc", ".py")
    
    return solution_key

def fetch_solution_file(s3, bucket: str, test_key: str) -> tuple[str, str | None]:
    """
    Fetch solution.py file for a given test_report.log key
    Returns: (solution_key, solution_content)
    """
    solution_key = get_solution_key_from_test_key(test_key)
    solution_content = read_object_text(s3, bucket, solution_key)
    
    # Validate that we got Python source code, not bytecode
    if solution_content:
        # Check for bytecode markers (Python bytecode starts with specific magic numbers)
        if (solution_content.startswith('\x03\xf3') or  # Python 3.11+ bytecode
            solution_content.startswith('\x0c\r') or    # Common bytecode marker
            solution_content.startswith('\x16\r') or    # Python 3.8+ bytecode
            solution_content.startswith('\x61\r') or    # Python 3.9+ bytecode
            solution_content.startswith('B\r') or       # Python 3.10+ bytecode
            solution_content.startswith('o\r') or       # Python 3.10+ bytecode
            '\x00\x00\x00\x00' in solution_content[:20] or  # Null bytes in header
            any(ord(c) > 127 for c in solution_content[:50] if ord(c) < 32)):  # Non-printable chars at start
            st.warning(f"⚠️ Detected bytecode file instead of source code: {solution_key}")
            return solution_key, None
        
        # Check if file is empty
        if len(solution_content.strip()) == 0:
            st.warning(f"📄 Solution file appears to be empty: {solution_key}")
            return solution_key, None
            
        # Basic check for Python source code patterns
        if not any(keyword in solution_content for keyword in ['def ', 'class ', 'import ', 'from ', '#', 'print', '=']):
            st.warning(f"🤔 File doesn't appear to contain Python source code: {solution_key}")
            return solution_key, None
    
    return solution_key, solution_content

def get_solutions_for_attempts(s3, attempts_df: pd.DataFrame, bucket1: str, bucket2: str) -> pd.DataFrame:
    """
    Fetch solution files for all attempts in the dataframe
    Returns a dataframe with solution information
    """
    solutions_data = []
    
    for _, row in attempts_df.iterrows():
        bucket = row.get('bucket', '')
        s3_key = row.get('s3_key', '')
        
        if not bucket or not s3_key:
            continue
            
        solution_key, solution_content = fetch_solution_file(s3, bucket, s3_key)
        
        solutions_data.append({
            'student_name': row['student_name'],
            'question': row['question'],
            'date': row['date'],
            'time': row['time'],
            'bucket': bucket,
            'solution_key': solution_key,
            'solution_content': solution_content,
            'solution_found': solution_content is not None,
            'pass_count': row['pass_count'],
            'fail_count': row['fail_count'],
            'total_tests': row['pass_count'] + row['fail_count'],
            'pass_rate': 0 if (row['pass_count'] + row['fail_count']) == 0 else round(100 * row['pass_count'] / (row['pass_count'] + row['fail_count']), 1)
        })
    
    return pd.DataFrame(solutions_data)

# ===================== ROW BUILDERS =====================
def build_rows_from(s3, bucket: str, key: str, meta: dict):
    content = read_object_text(s3, bucket, key)
    if content is None:
        return None, None
    p, f = parse_test_report_totals(content)
    summary_row = {
        "student_name": meta["student_name"],
        "date": meta["date"].isoformat(),
        "time": meta["time"].strftime("%H:%M:%S"),
        "question": meta["question"],
        "pass_count": p,
        "fail_count": f,
        "bucket": bucket,
        "s3_key": key,
        "attempt_ts": meta["dt_str"],   # label
        "attempt_dt": meta["dt_obj"],   # datetime object (sorting)
        "raw_log_excerpt": "\n".join([ln for ln in content.splitlines()[:10]]),
    }
    cases = parse_test_report_cases(content)
    case_rows = []
    for c in cases:
        case_rows.append({
            "student_name": meta["student_name"],
            "question": meta["question"],
            "date": meta["date"].isoformat(),
            "attempt_ts": meta["dt_str"],
            "attempt_dt": meta["dt_obj"],
            "visibility": c["visibility"],
            "case_index": c["case_index"],
            "case_title": c["case_title"],
            "status": c["status"]
        })
    return summary_row, case_rows

def discover_questions_for_range(s3, bucket1, bucket2, date_min, date_max, name_contains):
    qs = set()
    if bucket1.strip():
        try:
            for key in list_candidate_keys_bucket1(s3, bucket1.strip()):
                meta = key_to_meta_bucket1(key, date_min, date_max, name_contains)
                if meta:
                    qs.add(meta["question"])
        except ClientError:
            pass
    if bucket2.strip():
        try:
            for key in list_candidate_keys_bucket2(s3, bucket2.strip()):
                meta = key_to_meta_bucket2(key, date_min, date_max, name_contains)
                if meta:
                    qs.add(meta["question"])
        except ClientError:
            pass
    return sorted(qs)

def collect_rows(s3, bucket1, bucket2, date_min, date_max, name_contains, questions_filter,
                 latest_per_stu_q, latest_per_stu_any, latest_pass_per_stu, order_dir):
    summary_rows = []
    all_case_rows = []

    def q_ok(q):
        return (not questions_filter) or (q in questions_filter)

    # bucket1
    if bucket1.strip():
        try:
            for key in list_candidate_keys_bucket1(s3, bucket1.strip()):
                meta = key_to_meta_bucket1(key, date_min, date_max, name_contains)
                if meta and q_ok(meta["question"]):
                    sr, cr = build_rows_from(s3, bucket1.strip(), key, meta)
                    if sr: summary_rows.append(sr)
                    if cr: all_case_rows.extend(cr)
        except ClientError as e:
            st.error(f"Error listing {bucket1}: {e.response['Error'].get('Message','Error')}")

    # bucket2
    if bucket2.strip():
        try:
            for key in list_candidate_keys_bucket2(s3, bucket2.strip()):
                meta = key_to_meta_bucket2(key, date_min, date_max, name_contains)
                if meta and q_ok(meta["question"]):
                    sr, cr = build_rows_from(s3, bucket2.strip(), key, meta)
                    if sr: summary_rows.append(sr)
                    if cr: all_case_rows.extend(cr)
        except ClientError as e:
            st.error(f"Error listing {bucket2}: {e.response['Error'].get('Message','Error')}")

    if not summary_rows:
        return pd.DataFrame(), pd.DataFrame()

    df = pd.DataFrame(summary_rows)
    cases_df = pd.DataFrame(all_case_rows) if all_case_rows else pd.DataFrame(columns=[
        "student_name","question","date","attempt_ts","attempt_dt","visibility","case_index","case_title","status"
    ])

    # chronology
    ascending = (order_dir == "Oldest first")
    df = df.sort_values(by=["student_name","question","attempt_dt"], ascending=[True, True, ascending])
    cases_df = cases_df.sort_values(by=["student_name","question","attempt_dt","case_index"],
                                    ascending=[True, True, ascending, True])

    # latest-only hierarchy
    if latest_pass_per_stu:
        idx = (
            df[df["fail_count"]==0]
            .sort_values(by=["student_name","attempt_dt"], ascending=[True, False])
            .groupby("student_name", as_index=False).head(1).index
        )
        df = df.loc[idx].sort_values(by=["student_name","attempt_dt"], ascending=[True, ascending])
        keep_keys = set(zip(df["student_name"], df["question"], df["attempt_ts"]))
        cases_df = cases_df[[ (row.student_name, row.question, row.attempt_ts) in keep_keys
                             for row in cases_df.itertuples(index=False)]]
    elif latest_per_stu_any:
        idx = (
            df.sort_values(by=["student_name","attempt_dt"], ascending=[True, False])
              .groupby("student_name", as_index=False).head(1).index
        )
        df = df.loc[idx].sort_values(by=["student_name","attempt_dt"], ascending=[True, ascending])
        keep_keys = set(zip(df["student_name"], df["question"], df["attempt_ts"]))
        cases_df = cases_df[[ (row.student_name, row.question, row.attempt_ts) in keep_keys
                             for row in cases_df.itertuples(index=False)]]
    elif latest_per_stu_q:
        idx = (
            df.sort_values(by=["student_name","question","attempt_dt"], ascending=[True, True, False])
              .groupby(["student_name","question"], as_index=False).head(1).index
        )
        df = df.loc[idx].sort_values(by=["student_name","question","attempt_dt"], ascending=[True, True, ascending])
        keep_keys = set(zip(df["student_name"], df["question"], df["attempt_ts"]))
        cases_df = cases_df[[ (row.student_name, row.question, row.attempt_ts) in keep_keys
                             for row in cases_df.itertuples(index=False)]]

    attempts_table = (df[[
        "student_name","date","time","question","pass_count","fail_count","bucket","s3_key","attempt_ts"
    ]].rename(columns={"attempt_ts":"attempt_label"})).reset_index(drop=True)

    return attempts_table, cases_df

# ===================== INSIGHTS =====================
def build_student_insights(attempts_df: pd.DataFrame, cases_df: pd.DataFrame):
    reports = []
    if attempts_df.empty:
        return pd.DataFrame(columns=["student_name","insights","action_plan","anomalies"])

    case_stats = pd.DataFrame()
    if not cases_df.empty:
        case_stats = cases_df.groupby(["student_name","visibility","status"]).size().unstack(fill_value=0)

    for student, sub in attempts_df.groupby("student_name"):
        total_attempts = len(sub)
        total_pass = int(sub["pass_count"].sum())
        total_fail = int(sub["fail_count"].sum())
        denom = (total_pass + total_fail)
        pass_rate = 0 if denom == 0 else round(100*total_pass/denom, 1)

        vis_pass = vis_fail = hid_pass = hid_fail = 0
        if not case_stats.empty and student in case_stats.index.get_level_values(0):
            # Check if this specific student has Visible test cases
            if (student, "Visible") in case_stats.index:
                row = case_stats.loc[(student,"Visible")]
                vis_pass = int(row.get("PASS",0)); vis_fail=int(row.get("FAIL",0))
            # Check if this specific student has Hidden test cases
            if (student, "Hidden") in case_stats.index:
                row = case_stats.loc[(student,"Hidden")]
                hid_pass = int(row.get("PASS",0)); hid_fail=int(row.get("FAIL",0))

        sub_sorted = sub.sort_values("time", ascending=False)
        newest = sub_sorted.iloc[0]
        newest_q = newest["question"]; newest_pass=newest["pass_count"]; newest_fail=newest["fail_count"]

        strengths, gaps = [], []
        if vis_pass > 0 and hid_pass > 0 and hid_fail==0:
            strengths.append("Consistent across visible and hidden cases.")
        if vis_pass > hid_pass and hid_fail > 0:
            gaps.append("Hidden tests failing more than visible → strengthen edge-case handling.")
        if newest_fail > 0 and newest_pass == 0:
            gaps.append(f"Latest attempt on {newest_q} has only failures.")
        if total_pass==0 and total_fail>0:
            gaps.append("No passes overall — start from visible basics.")
        if total_fail==0 and total_pass>0:
            strengths.append("All green in the range — excellent.")

        actions = []
        if "Hidden tests failing more than visible → strengthen edge-case handling." in gaps:
            actions.append("Add boundary checks, error handling; write corner-case unit tests.")
        if newest_fail>0 and newest_pass==0:
            actions.append(f"Re-run {newest_q} locally with verbose logs; fix failing cases before next submission.")
        if total_pass==0:
            actions.append("Start with visible tests; implement a minimal working solution, then generalize.")
        if total_pass>0 and hid_fail>0:
            actions.append("Map failing hidden titles to functions; add targeted tests mirroring hidden patterns.")
        if not actions:
            actions.append("Continue incremental improvements; aim for stable hidden-case passes.")

        reports.append({
            "student_name": student,
            "insights": f"Summary: {total_attempts} attempt(s) | Pass: {total_pass} | Fail: {total_fail} | Pass rate: {pass_rate}%",
            "action_plan": " • " + "\n • ".join(actions),
            "anomalies": "—"
        })
    return pd.DataFrame(reports)

def build_instructor_plan(attempts_df: pd.DataFrame, cases_df: pd.DataFrame):
    if attempts_df.empty:
        return "No data.", pd.DataFrame(), pd.DataFrame(), pd.DataFrame()

    fail_titles = []
    if not cases_df.empty:
        fail_titles = [t for t in cases_df[cases_df["status"]=="FAIL"]["case_title"].dropna().tolist() if t.strip()]
    top_failed_df = pd.DataFrame(Counter(fail_titles).most_common(10), columns=["failed_case_title","count"])

    q_stats = attempts_df.groupby("question").agg(
        total_pass=("pass_count","sum"),
        total_fail=("fail_count","sum"),
        attempts=("question","count")
    ).reset_index()
    q_stats["pass_rate_%"] = q_stats.apply(lambda r: 0 if (r.total_pass+r.total_fail)==0 else round(100*r.total_pass/(r.total_pass+r.total_fail),1), axis=1)

    vis_stats = pd.DataFrame(columns=["visibility","pass","fail"])
    if not cases_df.empty:
        vis_stats = (cases_df.groupby(["visibility","status"]).size()
                     .unstack(fill_value=0)
                     .rename(columns={"PASS":"pass","FAIL":"fail"})
                     .reset_index())

    bullets = []
    if not top_failed_df.empty:
        bullets.append("Prioritize re-teach/review for **top failed case titles** (see table).")
    if not vis_stats.empty:
        hidden_row = vis_stats[vis_stats["visibility"]=="Hidden"]
        visible_row = vis_stats[vis_stats["visibility"]=="Visible"]
        hidden_fail = int(hidden_row["fail"].sum()) if not hidden_row.empty else 0
        visible_fail = int(visible_row["fail"].sum()) if not visible_row.empty else 0
        if hidden_fail > visible_fail:
            bullets.append("Hidden failures exceed visible → emphasize **robustness & edge-case thinking**.")
    if not q_stats.empty and q_stats.sort_values("pass_rate_%").iloc[0]["pass_rate_%"] < 50:
        hardest = q_stats.sort_values("pass_rate_%").iloc[0]
        bullets.append(f"Question **{hardest['question']}** has low pass rate ({hardest['pass_rate_%']}%) → plan a guided walkthrough.")
    if not bullets:
        bullets.append("Overall healthy performance — proceed with advanced scenarios and performance tuning labs.")

    plan = "Instructor Post-Test Plan:\n" + "\n".join([f"• {b}" for b in bullets])
    return plan, top_failed_df, q_stats, vis_stats

# ===================== PDF RENDERING =====================
def pdf_header_footer(c: canvas.Canvas, doc):
    # Header bar
    c.saveState()
    c.setFillColor(THEME["primary"])
    c.rect(0, A4[1] - 24, A4[0], 24, fill=True, stroke=False)
    # Title in header
    c.setFillColor(colors.white)
    c.setFont("Helvetica-Bold", 11)
    c.drawString(36, A4[1] - 18, "Assessment Insights")
    # Footer line + page number
    c.setStrokeColor(THEME["primary"])
    c.setLineWidth(0.5)
    c.line(36, 28, A4[0]-36, 28)
    c.setFillColor(THEME["muted"])
    c.setFont("Helvetica", 9)
    c.drawRightString(A4[0]-36, 14, f"Page {doc.page}")
    # Optional logo top-right
    if st.session_state.pdf_logo_bytes:
        try:
            c.drawImage(
                ImageReader(io.BytesIO(st.session_state.pdf_logo_bytes)),
                A4[0]-36-1.8*cm, A4[1]-24, 1.8*cm, 1.8*cm, mask='auto'
            )
        except Exception:
            pass
    c.restoreState()

def build_insights_pdf(date_min, date_max, instructor_plan, q_stats_df, vis_stats_df, student_reports_df) -> bytes:
    buf = io.BytesIO()
    doc = SimpleDocTemplate(
        buf, pagesize=A4,
        rightMargin=36, leftMargin=36, topMargin=48, bottomMargin=36
    )
    styles = getSampleStyleSheet()
    title = styles["Title"]; title.textColor = THEME["primary"]
    h2 = styles["Heading2"]; h2.textColor = THEME["primary"]
    normal = styles["Normal"]

    story = []
    story.append(Spacer(1, 12))
    story.append(Paragraph("Assessment Insights Report", title))
    story.append(Paragraph(f"<font color='{THEME['muted'].hexval()}'>Date Range: {date_min} to {date_max}</font>", normal))
    story.append(Spacer(1, 10))

    # Instructor plan
    story.append(Paragraph("Instructor Action Plan", h2))
    for line in instructor_plan.splitlines():
        if line.strip().startswith("•"):
            story.append(Paragraph(line.strip(), normal))
    story.append(Spacer(1, 10))

    # Question difficulty table
    if not q_stats_df.empty:
        story.append(Paragraph("Question Difficulty (Pass Rate %)", h2))
        data = [["Question","Pass","Fail","Attempts","Pass Rate %"]] + \
               q_stats_df[["question","total_pass","total_fail","attempts","pass_rate_%"]].values.tolist()
        tbl = Table(data, hAlign='LEFT', colWidths=[None, 2*cm, 2*cm, 2.5*cm, 2.5*cm])
        tbl.setStyle(TableStyle([
            ('BACKGROUND',(0,0),(-1,0), THEME["primary"]),
            ('TEXTCOLOR',(0,0),(-1,0), colors.white),
            ('FONTNAME',(0,0),(-1,0),'Helvetica-Bold'),
            ('ROWBACKGROUNDS',(0,1),(-1,-1), [colors.white, THEME["primary_light"]]),
            ('GRID',(0,0),(-1,-1), 0.4, THEME["primary"]),
            ('FONTSIZE',(0,0),(-1,-1), 9),
        ]))
        story.append(tbl)
        story.append(Spacer(1, 10))

    # Visible vs Hidden totals
    if not vis_stats_df.empty:
        story.append(Paragraph("Visible vs Hidden Case Totals", h2))
        vs = vis_stats_df.copy()
        vs["pass"] = vs["pass"].astype(int); vs["fail"] = vs["fail"].astype(int)
        data = [["Visibility","Pass","Fail"]] + vs[["visibility","pass","fail"]].values.tolist()
        tbl = Table(data, hAlign='LEFT', colWidths=[None, 2.5*cm, 2.5*cm])
        tbl.setStyle(TableStyle([
            ('BACKGROUND',(0,0),(-1,0), THEME["primary"]),
            ('TEXTCOLOR',(0,0),(-1,0), colors.white),
            ('FONTNAME',(0,0),(-1,0),'Helvetica-Bold'),
            ('GRID',(0,0),(-1,-1), 0.4, THEME["primary"]),
            ('FONTSIZE',(0,0),(-1,-1), 9),
        ]))
        story.append(tbl)
        story.append(Spacer(1, 10))

    # Per-student summaries
    if not student_reports_df.empty:
        story.append(Paragraph("Per-Student Summaries", h2))
        for _, r in student_reports_df.iterrows():
            story.append(Paragraph(f"<b>{r['student_name']}</b> — {r['insights']}", normal))
            story.append(Paragraph(r["action_plan"].replace(" • ", "• "), normal))
            story.append(Spacer(1, 6))

    doc.build(story, onFirstPage=pdf_header_footer, onLaterPages=pdf_header_footer)
    return buf.getvalue()

def build_per_question_packet(date_min, date_max, question_list, attempts_df, cases_df) -> bytes:
    """
    Multi-page PDF: each question page shows trend summary, hardest days, top failing titles, and coaching notes.
    """
    buf = io.BytesIO()
    doc = SimpleDocTemplate(
        buf, pagesize=A4,
        rightMargin=36, leftMargin=36, topMargin=48, bottomMargin=36
    )
    styles = getSampleStyleSheet()
    h1 = styles["Heading1"]; h1.textColor = THEME["primary"]
    h2 = styles["Heading2"]; h2.textColor = THEME["primary"]
    normal = styles["Normal"]

    story = []
    story.append(Spacer(1, 12))
    story.append(Paragraph("Per-Question Packet", h1))
    story.append(Paragraph(f"<font color='{THEME['muted'].hexval()}'>Date Range: {date_min} to {date_max}</font>", normal))
    story.append(Spacer(1, 12))

    for i, q in enumerate(question_list):
        q_attempts = attempts_df[attempts_df["question"]==q].copy()
        story.append(Paragraph(f"Question: {q}", h2))

        if q_attempts.empty:
            story.append(Paragraph("No attempts in range.", normal))
        else:
            q_attempts["date_only"] = pd.to_datetime(q_attempts["date"]).dt.date
            q_daily = q_attempts.groupby("date_only").agg(
                pass_sum=("pass_count","sum"),
                fail_sum=("fail_count","sum"),
                attempts=("question","count")
            ).reset_index()
            q_daily["pass_rate_%"] = q_daily.apply(
                lambda r: 0 if (r.pass_sum+r.fail_sum)==0 else round(100*r.pass_sum/(r.pass_sum+r.fail_sum),1), axis=1
            )
            total_p = int(q_attempts["pass_count"].sum())
            total_f = int(q_attempts["fail_count"].sum())
            rate = 0 if (total_p+total_f)==0 else round(100*total_p/(total_p+total_f),1)
            story.append(Paragraph(f"Total Pass: {total_p} • Total Fail: {total_f} • Pass rate: {rate}%", normal))

            if not q_daily.empty:
                worst = q_daily.sort_values("pass_rate_%").head(5)
                data = [["Date","Pass","Fail","Attempts","Pass Rate %"]] + \
                       worst[["date_only","pass_sum","fail_sum","attempts","pass_rate_%"]].values.tolist()
                tbl = Table(data, hAlign='LEFT', colWidths=[2.8*cm, 2*cm, 2*cm, 2.5*cm, 2.5*cm])
                tbl.setStyle(TableStyle([
                    ('BACKGROUND',(0,0),(-1,0), THEME["primary"]),
                    ('TEXTCOLOR',(0,0),(-1,0), colors.white),
                    ('FONTNAME',(0,0),(-1,0),'Helvetica-Bold'),
                    ('GRID',(0,0),(-1,-1), 0.4, THEME["primary"]),
                    ('FONTSIZE',(0,0),(-1,-1), 9),
                ]))
                story.append(Spacer(1, 6))
                story.append(Paragraph("Hardest Days", normal))
                story.append(tbl)

            if not cases_df.empty:
                q_cases = cases_df[cases_df["question"]==q]
                fails = [t for t in q_cases[q_cases["status"]=="FAIL"]["case_title"].dropna().tolist() if t.strip()]
                top_fail = Counter(fails).most_common(8)
                if top_fail:
                    data = [["Failed Case Title","Count"]] + [[t,c] for t,c in top_fail]
                    tbl = Table(data, hAlign='LEFT', colWidths=[None, 2*cm])
                    tbl.setStyle(TableStyle([
                        ('BACKGROUND',(0,0),(-1,0), THEME["primary"]),
                        ('TEXTCOLOR',(0,0),(-1,0), colors.white),
                        ('FONTNAME',(0,0),(-1,0),'Helvetica-Bold'),
                        ('ROWBACKGROUNDS',(0,1),(-1,-1), [colors.white, THEME["primary_light"]]),
                        ('GRID',(0,0),(-1,-1), 0.4, THEME["primary"]),
                        ('FONTSIZE',(0,0),(-1,-1), 9),
                    ]))
                    story.append(Spacer(1, 6))
                    story.append(Paragraph("Top Failing Case Titles", normal))
                    story.append(tbl)

            notes = [
                "Emphasize boundary conditions & error handling for hidden failures.",
                "Ask students to write small property-based tests for edge cases.",
                "Provide a guided walkthrough of the most failed scenario(s).",
            ]
            story.append(Spacer(1, 6))
            story.append(Paragraph("<b>Coaching Notes</b>", normal))
            for n in notes:
                story.append(Paragraph(f"• {n}", normal))

        if i < len(question_list)-1:
            story.append(PageBreak())

    doc.build(story, onFirstPage=pdf_header_footer, onLaterPages=pdf_header_footer)
    return buf.getvalue()

# ===================== DISCOVERY =====================
if refresh_q_btn:
    s3 = make_s3_client()
    with st.spinner("Discovering questions for range…"):
        st.session_state.available_questions = discover_questions_for_range(
            s3, bucket1, bucket2, date_min, date_max, name_contains
        )
    st.success(f"Found {len(st.session_state.available_questions)} question(s) in range.")

# ===================== SCAN =====================
# Initialize session state for persistent data
if 'attempts_df' not in st.session_state:
    st.session_state.attempts_df = pd.DataFrame()
if 'cases_df' not in st.session_state:
    st.session_state.cases_df = pd.DataFrame()

# Use session state data
attempts_df = st.session_state.attempts_df
cases_df = st.session_state.cases_df

if scan_btn:
    s3 = make_s3_client()
    # resolve latest-only priority: PASS > any > per_q
    use_latest_pass = bool(latest_pass_only_per_student)
    use_latest_any = bool(latest_only_per_student_any and not use_latest_pass)
    use_latest_per_q = bool(latest_only_per_student_question and not (use_latest_pass or use_latest_any))

    # Progress bar for better user experience
    progress_bar = st.progress(0)
    status_text = st.empty()
    
    status_text.text("🔍 Initializing S3 client...")
    progress_bar.progress(10)
    
    status_text.text("📂 Scanning S3 buckets for data...")
    progress_bar.progress(30)

    with st.spinner("Processing logs..."):
        attempts_df, cases_df = collect_rows(
            s3=s3,
            bucket1=bucket1,
            bucket2=bucket2,
            date_min=date_min,
            date_max=date_max,
            name_contains=name_contains.strip(),
            questions_filter=question_multiselect,  # [] means all
            latest_per_stu_q=use_latest_per_q,
            latest_per_stu_any=use_latest_any,
            latest_pass_per_stu=use_latest_pass,
            order_dir=order_dir,
        )
    
    status_text.text("📊 Processing data and building insights...")
    progress_bar.progress(70)
    
    # Auto-load all available questions for current date
    if not attempts_df.empty:
        st.session_state.available_questions = sorted(attempts_df["question"].unique())
    
    # Store data in session state for persistence
    st.session_state.attempts_df = attempts_df
    st.session_state.cases_df = cases_df
    
    status_text.text("✅ Data loading complete!")
    progress_bar.progress(100)
    
    # Clear progress indicators after a moment
    import time
    time.sleep(1)
    progress_bar.empty()
    status_text.empty()

# ===================== DATA STATUS =====================
if not attempts_df.empty:
    col1, col2, col3 = st.columns([2, 1, 1])
    with col1:
        st.success(f"📊 Loaded: {len(attempts_df)} attempts from {attempts_df['student_name'].nunique()} students")
    with col2:
        if st.button("🔄 Clear Data"):
            st.session_state.attempts_df = pd.DataFrame()
            st.session_state.cases_df = pd.DataFrame()
            st.session_state.available_questions = []
            st.rerun()
    with col3:
        questions_loaded = len(st.session_state.get('available_questions', []))
        st.info(f"📋 {questions_loaded} questions")

# ===================== TABS =====================
tab_attempts, tab_insights, tab_trends, tab_drill, tab_qdrill, tab_solutions = st.tabs(
    ["📄 Attempts", "🧠 Insights", "📈 Trends", "🔎 Drill-down", "❓ Question Drill-down", "📁 Solutions Analysis"]
)

with tab_attempts:
    st.subheader("Attempts")
    if attempts_df.empty:
        st.info("Scan to see attempts.")
    else:
        st.dataframe(attempts_df, width="stretch")
        st.download_button(
            "⬇️ Download Attempts CSV",
            data=attempts_df.to_csv(index=False).encode("utf-8"),
            file_name=f"attempts_{date_min.isoformat()}_{date_max.isoformat()}.csv",
            mime="text/csv",
        )

        c1, c2, c3, c4 = st.columns(4)
        with c1: st.metric("Unique Students", attempts_df["student_name"].nunique())
        with c2: st.metric("Questions", attempts_df["question"].nunique())
        with c3: st.metric("Total Passed", int(attempts_df["pass_count"].sum()))
        with c4: st.metric("Total Failed", int(attempts_df["fail_count"].sum()))

        st.divider()
        if not cases_df.empty:
            st.caption("Case-level rows extracted from logs (for insights/trends).")
            st.dataframe(cases_df, width="stretch")

with tab_insights:
    st.subheader("Student Insights")
    if attempts_df.empty:
        st.info("Scan to see insights.")
    else:
        student_reports = build_student_insights(attempts_df, cases_df)
        
        if not student_reports.empty:
            # Summary metrics
            col1, col2, col3 = st.columns(3)
            with col1:
                # Calculate pass rate from raw data since the reports don't have individual pass rates
                total_pass = attempts_df["pass_count"].sum()
                total_fail = attempts_df["fail_count"].sum()
                overall_pass_rate = 0 if (total_pass + total_fail) == 0 else round(100 * total_pass / (total_pass + total_fail), 1)
                st.metric("Overall Pass Rate", f"{overall_pass_rate:.1f}%")
            with col2:
                total_students = len(student_reports)
                st.metric("Active Students", total_students)
            with col3:
                # Count students with low performance (estimate from insights text)
                struggling_count = len([idx for idx, row in student_reports.iterrows() 
                                     if "Pass rate: 0%" in row['insights'] or "No passes" in row['action_plan']])
                st.metric("Students Needing Help", struggling_count)
            
            st.divider()
            
            # Display student reports in a clean format
            for idx, report in student_reports.iterrows():
                # Extract pass rate from insights text for color coding
                insights_text = report['insights']
                pass_rate_match = re.search(r'Pass rate: (\d+(?:\.\d+)?)%', insights_text)
                pass_rate = float(pass_rate_match.group(1)) if pass_rate_match else 0
                
                pass_rate_color = "🟢" if pass_rate >= 80 else "🟡" if pass_rate >= 50 else "🔴"
                
                with st.expander(f"{pass_rate_color} {report['student_name']} - {pass_rate}% pass rate"):
                    col1, col2 = st.columns(2)
                    with col1:
                        st.write("**📊 Summary:**")
                        st.write(report['insights'])
                    
                    with col2:
                        st.write("**🎯 Action Plan:**")
                        st.write(report['action_plan'])
        else:
            st.info("No student data found for the selected range.")

with tab_trends:
    st.subheader("📈 Performance Trends & Analytics")
    if attempts_df.empty:
        st.info("Scan to see performance trends.")
    else:
        # Prepare data
        tmp = attempts_df.copy()
        tmp["date_only"] = pd.to_datetime(tmp["date"]).dt.date
        tmp["total_tests"] = tmp["pass_count"] + tmp["fail_count"]
        tmp["pass_rate"] = tmp.apply(lambda r: 0 if r.total_tests == 0 else round(100 * r.pass_count / r.total_tests, 1), axis=1)
        
        # Top-level metrics
        col1, col2, col3, col4 = st.columns(4)
        with col1:
            avg_pass_rate = tmp[tmp["total_tests"] > 0]["pass_rate"].mean() if len(tmp[tmp["total_tests"] > 0]) > 0 else 0
            st.metric("📊 Avg Pass Rate", f"{avg_pass_rate:.1f}%")
        with col2:
            improving_students = sum(tmp.groupby("student_name")["pass_rate"].apply(lambda x: x.iloc[-1] > x.iloc[0] if len(x) > 1 else False)) if len(tmp) > 0 else 0
            st.metric("📈 Improving Students", improving_students)
        with col3:
            most_active_question = tmp["question"].value_counts().index[0] if len(tmp) > 0 else "N/A"
            st.metric("🔥 Most Attempted", most_active_question)
        with col4:
            hardest_question = tmp.groupby("question")["pass_rate"].mean().sort_values().index[0] if len(tmp) > 0 else "N/A"
            st.metric("🎯 Needs Focus", hardest_question)
        
        st.divider()
        
        # Performance distribution
        st.markdown("### 🎯 **Student Performance Distribution**")
        performance_ranges = pd.cut(tmp["pass_rate"], bins=[0, 50, 80, 100], labels=["Struggling (<50%)", "Developing (50-80%)", "Proficient (80%+)"])
        perf_counts = performance_ranges.value_counts()
        
        col1, col2 = st.columns([2, 1])
        with col1:
            if len(perf_counts) > 0:
                st.bar_chart(perf_counts)
        with col2:
            st.markdown("**📋 Action Items:**")
            if perf_counts.get("Struggling (<50%)", 0) > 0:
                st.write(f"🔴 {perf_counts.get('Struggling (<50%)', 0)} students need immediate help")
            if perf_counts.get("Developing (50-80%)", 0) > 0:
                st.write(f"🟡 {perf_counts.get('Developing (50-80%)', 0)} students close to proficiency")
            if perf_counts.get("Proficient (80%+)", 0) > 0:
                st.write(f"🟢 {perf_counts.get('Proficient (80%+)', 0)} students performing well")
        
        # Question difficulty analysis
        st.markdown("### 📊 **Question Difficulty Analysis**")
        q_stats = tmp.groupby("question").agg({
            "pass_rate": "mean",
            "student_name": "nunique",
            "question": "count"
        }).round(1)
        q_stats.columns = ["Avg Pass Rate %", "Students Attempted", "Total Attempts"]
        q_stats = q_stats.sort_values("Avg Pass Rate %")
        
        col1, col2 = st.columns([3, 1])
        with col1:
            st.bar_chart(q_stats["Avg Pass Rate %"])
        with col2:
            st.markdown("**🎯 Priority Questions:**")
            hardest_3 = q_stats.head(3)
            for q, data in hardest_3.iterrows():
                st.write(f"📌 **{q}**: {data['Avg Pass Rate %']:.1f}%")
        
        # Time-based trends
        if len(tmp["date_only"].unique()) > 1:
            st.markdown("### ⏰ **Performance Over Time**")
            daily_trends = tmp.groupby("date_only").agg({
                "pass_rate": "mean",
                "student_name": "nunique",
                "question": "count"
            }).round(1)
            daily_trends.columns = ["Daily Avg Pass Rate %", "Active Students", "Total Attempts"]
            
            col1, col2 = st.columns(2)
            with col1:
                st.line_chart(daily_trends["Daily Avg Pass Rate %"])
                st.caption("📈 Daily average pass rate trend")
            with col2:
                st.bar_chart(daily_trends["Total Attempts"])
                st.caption("📊 Daily attempt volume")

with tab_drill:
    st.subheader("🔍 Student Deep Dive Analysis")
    if attempts_df.empty:
        st.info("Scan to analyze individual students.")
    else:
        # Student selector with performance preview
        students = sorted(attempts_df["student_name"].unique())
        student_preview = {}
        for s in students:
            s_data = attempts_df[attempts_df["student_name"] == s]
            total = s_data["pass_count"].sum() + s_data["fail_count"].sum()
            pass_rate = 0 if total == 0 else round(100 * s_data["pass_count"].sum() / total, 1)
            emoji = "🟢" if pass_rate >= 80 else "🟡" if pass_rate >= 50 else "🔴"
            student_preview[f"{emoji} {s} ({pass_rate}%)"] = s
        
        display_name = st.selectbox("🎯 Select Student to Analyze", list(student_preview.keys()))
        sel_student = student_preview[display_name]
        
        # Get student data
        student_data = attempts_df[attempts_df["student_name"] == sel_student].copy()
        student_data["datetime"] = pd.to_datetime(student_data["date"] + " " + student_data["time"])
        student_data = student_data.sort_values("datetime")
        student_data["total_tests"] = student_data["pass_count"] + student_data["fail_count"]
        student_data["pass_rate"] = student_data.apply(lambda r: 0 if r.total_tests == 0 else round(100 * r.pass_count / r.total_tests, 1), axis=1)
        
        if student_data.empty:
            st.warning("No data for this student.")
        else:
            # Student performance overview
            col1, col2, col3, col4 = st.columns(4)
            with col1:
                total_attempts = len(student_data)
                st.metric("📝 Total Attempts", total_attempts)
            with col2:
                avg_pass_rate = student_data["pass_rate"].mean()
                st.metric("📊 Avg Pass Rate", f"{avg_pass_rate:.1f}%")
            with col3:
                questions_tried = student_data["question"].nunique()
                st.metric("📋 Questions Tried", questions_tried)
            with col4:
                latest_attempt = student_data.iloc[-1]
                trend = "📈" if len(student_data) > 1 and latest_attempt["pass_rate"] > student_data.iloc[0]["pass_rate"] else "📉" if len(student_data) > 1 else "➡️"
                st.metric("📈 Trend", trend)
            
            st.divider()
            
            # Performance timeline
            col1, col2 = st.columns([2, 1])
            with col1:
                st.markdown("### 📈 **Performance Timeline**")
                timeline_data = student_data.set_index("datetime")[["pass_rate"]]
                st.line_chart(timeline_data)
                st.caption("Performance trend over time")
            
            with col2:
                st.markdown("### 🎯 **Question Performance**")
                q_performance = student_data.groupby("question")["pass_rate"].mean().sort_values(ascending=False)
                if len(q_performance) > 0:
                    st.markdown("**Strongest:**")
                    for q, rate in q_performance.head(3).items():
                        st.write(f"🟢 {q}: {rate:.1f}%")
                    
                    if len(q_performance) > 3:
                        st.markdown("**Needs Work:**")
                        for q, rate in q_performance.tail(2).items():
                            st.write(f"🔴 {q}: {rate:.1f}%")
            
            # Recent activity analysis
            st.markdown("### 🕒 **Recent Activity Analysis**")
            recent_data = student_data.tail(5)  # Last 5 attempts
            
            col1, col2 = st.columns([3, 1])
            with col1:
                # Create a more readable recent attempts table
                display_recent = recent_data[["datetime", "question", "pass_count", "fail_count", "pass_rate"]].copy()
                display_recent["datetime"] = display_recent["datetime"].dt.strftime("%Y-%m-%d %H:%M")
                display_recent.columns = ["Time", "Question", "Passed", "Failed", "Pass Rate %"]
                st.dataframe(display_recent, width="stretch", hide_index=True)
            
            with col2:
                st.markdown("**🎯 Recommendations:**")
                if avg_pass_rate < 50:
                    st.write("🔴 Focus on fundamentals")
                    st.write("• Review basic concepts")
                    st.write("• Practice visible test cases")
                elif avg_pass_rate < 80:
                    st.write("🟡 Almost there!")
                    st.write("• Work on edge cases")
                    st.write("• Review hidden test failures")
                else:
                    st.write("🟢 Great performance!")
                    st.write("• Help other students")
                    st.write("• Try advanced problems")

with tab_qdrill:
    st.subheader("❓ Question Analysis & Insights")
    if attempts_df.empty:
        st.info("Scan to analyze questions.")
    else:
        # Question selector with difficulty preview
        q_options = sorted(attempts_df["question"].unique())
        question_preview = {}
        for q in q_options:
            q_data = attempts_df[attempts_df["question"] == q]
            total = q_data["pass_count"].sum() + q_data["fail_count"].sum()
            avg_pass_rate = 0 if total == 0 else round(100 * q_data["pass_count"].sum() / total, 1)
            difficulty = "🟢 Easy" if avg_pass_rate >= 80 else "🟡 Medium" if avg_pass_rate >= 50 else "🔴 Hard"
            student_count = q_data["student_name"].nunique()
            question_preview[f"{q} - {difficulty} ({avg_pass_rate}%, {student_count} students)"] = q
        
        display_name = st.selectbox("🎯 Select Question to Analyze", list(question_preview.keys()))
        sel_q = question_preview[display_name]
        
        q_attempts = attempts_df[attempts_df["question"] == sel_q].copy()
        
        if q_attempts.empty:
            st.warning("No attempts for this question.")
        else:
            q_attempts["total_tests"] = q_attempts["pass_count"] + q_attempts["fail_count"]
            q_attempts["pass_rate"] = q_attempts.apply(lambda r: 0 if r.total_tests == 0 else round(100 * r.pass_count / r.total_tests, 1), axis=1)
            
            # Question overview metrics
            col1, col2, col3, col4 = st.columns(4)
            with col1:
                total_attempts = len(q_attempts)
                st.metric("📝 Total Attempts", total_attempts)
            with col2:
                unique_students = q_attempts["student_name"].nunique()
                st.metric("👥 Students Attempted", unique_students)
            with col3:
                avg_pass_rate = q_attempts["pass_rate"].mean()
                difficulty_emoji = "🟢" if avg_pass_rate >= 80 else "🟡" if avg_pass_rate >= 50 else "🔴"
                st.metric("📊 Avg Pass Rate", f"{difficulty_emoji} {avg_pass_rate:.1f}%")
            with col4:
                struggling_students = len(q_attempts[q_attempts["pass_rate"] < 50]["student_name"].unique())
                st.metric("🆘 Need Help", struggling_students)
            
            st.divider()
            
            # Student performance distribution for this question
            col1, col2 = st.columns([2, 1])
            with col1:
                st.markdown("### 📊 **Student Performance Distribution**")
                perf_bins = pd.cut(q_attempts["pass_rate"], bins=[0, 50, 80, 100], labels=["Struggling", "Developing", "Proficient"])
                perf_counts = perf_bins.value_counts()
                if len(perf_counts) > 0:
                    st.bar_chart(perf_counts)
                else:
                    st.info("No performance data available")
            
            with col2:
                st.markdown("### 🎯 **Intervention Needed**")
                struggling_list = q_attempts[q_attempts["pass_rate"] < 50]["student_name"].unique()
                if len(struggling_list) > 0:
                    st.markdown("**Students needing help:**")
                    for student in struggling_list[:5]:  # Show top 5
                        student_rate = q_attempts[q_attempts["student_name"] == student]["pass_rate"].iloc[-1]
                        st.write(f"🔴 {student}: {student_rate:.1f}%")
                    if len(struggling_list) > 5:
                        st.write(f"... and {len(struggling_list) - 5} more")
                else:
                    st.success("🎉 All students performing well!")
            
            # Performance over time (if multiple dates)
            if len(q_attempts["date"].unique()) > 1:
                st.markdown("### 📈 **Performance Trend Over Time**")
                q_attempts["date_only"] = pd.to_datetime(q_attempts["date"]).dt.date
                daily_stats = q_attempts.groupby("date_only").agg({
                    "pass_rate": "mean",
                    "student_name": "nunique",
                    "question": "count"
                }).round(1)
                daily_stats.columns = ["Avg Pass Rate %", "Active Students", "Attempts"]
                
                col1, col2 = st.columns(2)
                with col1:
                    st.line_chart(daily_stats["Avg Pass Rate %"])
                    st.caption("📈 Average pass rate trend")
                with col2:
                    st.bar_chart(daily_stats["Attempts"])
                    st.caption("📊 Daily attempt volume")
            
            # Top performers vs strugglers
            st.markdown("### 🏆 **Top Performers vs 🆘 Need Support**")
            col1, col2 = st.columns(2)
            
            with col1:
                st.markdown("**🏆 Top Performers (≥80%)**")
                top_performers = q_attempts[q_attempts["pass_rate"] >= 80].groupby("student_name")["pass_rate"].max().sort_values(ascending=False)
                if len(top_performers) > 0:
                    for student, rate in top_performers.head(5).items():
                        st.write(f"🟢 {student}: {rate:.1f}%")
                else:
                    st.write("No students above 80% yet")
            
            with col2:
                st.markdown("**🆘 Need Support (<50%)**")
                strugglers = q_attempts[q_attempts["pass_rate"] < 50].groupby("student_name")["pass_rate"].max().sort_values()
                if len(strugglers) > 0:
                    for student, rate in strugglers.head(5).items():
                        st.write(f"🔴 {student}: {rate:.1f}%")
                    
                    # Actionable recommendations
                    st.markdown("**💡 Recommendations:**")
                    st.write("• Schedule 1-on-1 help sessions")
                    st.write("• Review fundamental concepts")
                    st.write("• Provide additional practice problems")
                else:
                    st.success("🎉 No students struggling!")
            
            # Recent activity summary
            st.markdown("### 🕒 **Recent Activity Summary**")
            recent_attempts = q_attempts.sort_values(["date", "time"]).tail(10)
            display_recent = recent_attempts[["student_name", "date", "time", "pass_count", "fail_count", "pass_rate"]].copy()
            display_recent.columns = ["Student", "Date", "Time", "Passed", "Failed", "Pass Rate %"]
            st.dataframe(display_recent, width="stretch", hide_index=True)

with tab_solutions:
    st.subheader("� Solutions Analysis")
    if attempts_df.empty:
        st.info("Scan to see solution analysis.")
    else:
        st.markdown("### 🔍 **Auto-Fetching Solutions from S3**")
        
        # Progress indicator for fetching solutions
        with st.spinner("Fetching solution files from S3..."):
            s3 = make_s3_client()
            solutions_df = get_solutions_for_attempts(s3, attempts_df, bucket1, bucket2)
        
        if solutions_df.empty:
            st.warning("No solution data could be retrieved.")
        else:
            # Filter controls
            st.markdown("### 🎛️ **Filter Solutions**")
            col1, col2, col3 = st.columns(3)
            
            with col1:
                student_filter = st.selectbox(
                    "👤 Student", 
                    ["All"] + sorted(solutions_df["student_name"].unique()),
                    key="solution_student_filter"
                )
            
            with col2:
                question_filter = st.selectbox(
                    "❓ Question", 
                    ["All"] + sorted(solutions_df["question"].unique()),
                    key="solution_question_filter"
                )
            
            with col3:
                performance_filter = st.selectbox(
                    "📊 Performance", 
                    ["All", "Failed Tests (0-99%)", "Perfect Solutions (100%)", "Solutions Not Found"],
                    key="solution_performance_filter"
                )
            
            # Apply filters
            filtered_solutions = solutions_df.copy()
            
            if student_filter != "All":
                filtered_solutions = filtered_solutions[filtered_solutions["student_name"] == student_filter]
            
            if question_filter != "All":
                filtered_solutions = filtered_solutions[filtered_solutions["question"] == question_filter]
            
            if performance_filter == "Failed Tests (0-99%)":
                filtered_solutions = filtered_solutions[filtered_solutions["pass_rate"] < 100]
            elif performance_filter == "Perfect Solutions (100%)":
                filtered_solutions = filtered_solutions[filtered_solutions["pass_rate"] == 100]
            elif performance_filter == "Solutions Not Found":
                filtered_solutions = filtered_solutions[~filtered_solutions["solution_found"]]
            
            if filtered_solutions.empty:
                st.warning("No solutions match the selected filters.")
            else:
                # Summary metrics
                col1, col2, col3, col4 = st.columns(4)
                with col1:
                    total_attempts = len(filtered_solutions)
                    st.metric("📝 Total Attempts", total_attempts)
                
                with col2:
                    solutions_found = len(filtered_solutions[filtered_solutions["solution_found"]])
                    st.metric("📂 Solutions Found", solutions_found, delta=f"{solutions_found/total_attempts*100:.1f}%")
                
                with col3:
                    perfect_solutions = len(filtered_solutions[filtered_solutions["pass_rate"] == 100])
                    st.metric("✅ Perfect Solutions", perfect_solutions)
                
                with col4:
                    avg_pass_rate = filtered_solutions["pass_rate"].mean()
                    st.metric("📊 Avg Pass Rate", f"{avg_pass_rate:.1f}%")
                
                st.divider()
                
                # Solutions display
                st.markdown("### � **Solution Files Analysis**")
                
                for _, solution in filtered_solutions.iterrows():
                    student = solution["student_name"]
                    question = solution["question"]
                    date = solution["date"]
                    time = solution["time"]
                    pass_rate = solution["pass_rate"]
                    solution_found = solution["solution_found"]
                    solution_content = solution["solution_content"]
                    solution_key = solution["solution_key"]
                    
                    # Create unique identifier for this attempt
                    unique_id = f"{student}_{question}_{date}_{time}".replace(":", "").replace("-", "")
                    
                    # Status color coding
                    if not solution_found:
                        status_emoji = "❌"
                        status_text = "Solution Not Found"
                        bg_color = "#ffebee"
                    elif pass_rate == 100:
                        status_emoji = "🟢"
                        status_text = "Perfect Solution"
                        bg_color = "#e8f5e8"
                    elif pass_rate >= 50:
                        status_emoji = "🟡"
                        status_text = "Partial Success"
                        bg_color = "#fff8e1"
                    else:
                        status_emoji = "🔴"
                        status_text = "Failed Tests"
                        bg_color = "#ffebee"
                    
                    # Display each solution in an expandable container
                    with st.expander(f"{status_emoji} {student} - {question} | {status_text} ({pass_rate}%)"):
                        col1, col2 = st.columns([3, 1])
                        
                        with col1:
                            if solution_found and solution_content:
                                st.markdown("**� Solution Code:**")
                                st.code(solution_content, language="python")
                                
                                # Check if this might be bytecode (additional validation)
                                if len([c for c in solution_content[:200] if ord(c) > 127]) > 20:
                                    st.error("⚠️ **Warning: This appears to be bytecode, not source code**")
                                    st.info("Please upload the actual Python source file (.py) instead of compiled bytecode (.pyc)")
                                
                                # File validation and analysis
                                lines_count = len(solution_content.split('\n'))
                                st.caption(f"📏 Lines of code: {lines_count} | 📁 File: solution.py")
                                
                                # Validate Python source code
                                if not (solution_content.strip().startswith('import ') or 
                                       'def ' in solution_content or 
                                       'class ' in solution_content or 
                                       solution_content.strip().startswith('#')):
                                    st.warning("⚠️ This file may not be standard Python source code")
                                
                                # Check for common issues
                                issues = []
                                if "print(" in solution_content and pass_rate < 100:
                                    issues.append("🔍 Contains print statements - may affect test output")
                                if "input(" in solution_content:
                                    issues.append("⚠️ Contains input() calls - may cause hanging")
                                if "import os" in solution_content or "import sys" in solution_content:
                                    issues.append("�️ Uses system imports - review for security")
                                
                                if issues:
                                    st.markdown("**⚠️ Potential Issues:**")
                                    for issue in issues:
                                        st.write(f"• {issue}")
                            else:
                                st.error(f"❌ **Solution file not found**")
                                st.info(f"Expected location: `{solution_key}`")
                                st.markdown("**💡 To upload solutions:**")
                                st.write("1. Navigate to the same S3 directory as test_report.log")
                                st.write("2. Upload your Python file as `solution.py`")
                                st.write("3. Refresh this page to see the solution")
                        
                        with col2:
                            st.markdown("**📊 Test Results:**")
                            st.metric("Pass Rate", f"{pass_rate}%")
                            st.write(f"✅ Passed: {solution['pass_count']}")
                            st.write(f"❌ Failed: {solution['fail_count']}")
                            st.write(f"📅 Date: {solution['date']}")
                            st.write(f"⏰ Time: {solution['time']}")
                            
                            # Action buttons
                            st.markdown("**🎯 Actions:**")
                            if solution_found and pass_rate == 100:
                                st.success("✅ Use as reference")
                            elif solution_found and pass_rate >= 50:
                                st.warning("🔧 Needs minor fixes")
                            elif solution_found:
                                st.error("� Needs major revision")
                            else:
                                st.info("📤 Upload solution needed")
                            
                            # Download solution button
                            if solution_found and solution_content:
                                st.download_button(
                                    "📥 Download Code",
                                    data=solution_content,
                                    file_name=f"{student}_{question}_solution.py",
                                    mime="text/plain",
                                    key=f"download_{unique_id}"
                                )
                
                # Export options
                st.divider()
                st.markdown("### � **Export Options**")
                col1, col2 = st.columns(2)
                
                with col1:
                    # Export solutions summary
                    summary_data = filtered_solutions[["student_name", "question", "pass_rate", "solution_found", "date", "time"]].copy()
                    summary_data.columns = ["Student", "Question", "Pass Rate %", "Solution Found", "Date", "Time"]
                    
                    st.download_button(
                        "📊 Download Solutions Summary (CSV)",
                        data=summary_data.to_csv(index=False).encode("utf-8"),
                        file_name=f"solutions_summary_{date_min.isoformat()}_{date_max.isoformat()}.csv",
                        mime="text/csv"
                    )
                
                with col2:
                    if st.button("📈 Show Quick Stats"):
                        status_summary = {
                            "Perfect Solutions (100%)": len(filtered_solutions[filtered_solutions["pass_rate"] == 100]),
                            "Partial Success (50-99%)": len(filtered_solutions[(filtered_solutions["pass_rate"] >= 50) & (filtered_solutions["pass_rate"] < 100)]),
                            "Failed Solutions (0-49%)": len(filtered_solutions[filtered_solutions["pass_rate"] < 50]),
                            "Solutions Not Found": len(filtered_solutions[~filtered_solutions["solution_found"]])
                        }
                        st.bar_chart(status_summary)

# ===================== HELP =====================
with st.expander("Help & Notes"):
    st.markdown(f"""
- **Date range is IST**; we parse timestamps from folder names: `Name_YYYYMMDDThhmmss`.
- Latest-only priority: **Latest PASS per student** > Latest per student (any) > Latest per student & question.
- **Insights → Export PDF** creates a purple-themed report with header/footer and optional logo.
- **Per-Question Packet**: one multi-page PDF covering each question’s trend, hardest days, failing titles, and coaching notes.
- S3 paths:
  - Bucket #1: `submissions/<Student_YYYYMMDDThhmmss>/<qXXX>/test_report.log`
  - Bucket #2: `<Student_YYYYMMDDThhmmss>/<qXXX>/test_report.log`
- IAM required: `s3:ListBucket`, `s3:GetObject`, and for uploads `s3:PutObject`.
""")
