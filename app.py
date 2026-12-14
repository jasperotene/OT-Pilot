"""OT Pilot - Streamlit UI.

Put this file in the project root (next to main.py) and run:
    pip install streamlit apscheduler cloudinary Pillow
    streamlit run app.py
"""
import os
import re
import json
import tempfile
from datetime import datetime, date, timedelta

import streamlit as st
from dotenv import load_dotenv

load_dotenv()
st.set_page_config(page_title="OT Pilot", page_icon="🚀", layout="wide")

from core.content_manager import get_all_content, save_content, DATA_FILE, DATA_DIR

# Optional pieces: a missing key or package shouldn't stop the whole UI loading.
ERR = {}
try:
    from core.ai_engine import AIEngine
    from core.content_generator import build_content_prompt
    from core.content_strategist import build_strategy_prompt
except Exception as e:
    ERR["AI"] = str(e)
try:
    from core.image_generator import generate_image
except Exception as e:
    ERR["Images"] = str(e)
try:
    from core.cloudinary_uploader import upload_image
except Exception as e:
    ERR["Upload"] = str(e)
try:
    from apscheduler.schedulers.background import BackgroundScheduler
    from core.publishing_engine import check_scheduled_posts
except Exception as e:
    ERR["Publisher"] = str(e)

PAGES = ["Dashboard", "Create post", "Content strategist", "Library", "Status"]
PLATFORMS = ["Instagram", "Facebook", "LinkedIn", "TikTok", "YouTube"]
STYLES = {"Graphic design": "graphic", "Photographic": "photographic",
          "Illustration": "illustration", "Infographic": "infographic"}
BRAND = ["dark charcoal", "neon green", "white"]
IMG_NOTE = ("Premium modern SaaS editorial design. Create a visually striking "
            "composition that communicates the topic immediately. "
            "No text, letters, numbers or logos in the artwork.")
ENV_VARS = ["GEMINI_API_KEY", "CLOUDFLARE_ACCOUNT_ID", "CLOUDFLARE_API_TOKEN",
            "CLOUDINARY_URL", "INSTAGRAM_ACCESS_TOKEN", "FACEBOOK_PAGE_ID",
            "FACEBOOK_PAGE_ACCESS_TOKEN"]
BADGES = {"draft": "📝 Draft", "scheduled": "🗓️ Scheduled",
          "published": "✅ Published", "failed": "⚠️ Failed"}

st.markdown("""<style>
button[kind="primary"], [data-testid="stBaseButton-primary"] {color:#101827 !important; font-weight:600;}
.block-container {padding-top: 2rem;}
</style>""", unsafe_allow_html=True)


# ---------- helpers ----------
def need(*keys):
    bad = {k: ERR[k] for k in keys if k in ERR}
    for k, v in bad.items():
        st.error(f"{k} is unavailable: {v}")
    if bad:
        st.stop()


def flash(msg, kind="success"):
    st.session_state["_flash"] = (kind, msg)


def show_flash():
    f = st.session_state.pop("_flash", None)
    if f:
        getattr(st, f[0])(f[1])


def now():
    return datetime.now().isoformat()


def save_posts(posts):
    """Atomic write so a crash can't leave a half-written JSON file."""
    os.makedirs(DATA_DIR, exist_ok=True)
    fd, tmp = tempfile.mkstemp(dir=DATA_DIR, suffix=".tmp")
    with os.fdopen(fd, "w", encoding="utf-8") as f:
        json.dump(posts, f, indent=4, ensure_ascii=False)
    os.replace(tmp, DATA_FILE)


def get_post(pid):
    return next((p for p in get_all_content() if str(p.get("id")) == str(pid)), None)


def update_post(pid, mutate):
    """Re-read from disk, change one post, save."""
    posts = get_all_content()
    for p in posts:
        if str(p.get("id")) == str(pid):
            mutate(p)
            save_posts(posts)
            return True
    return False


def category(post):
    status, pub = post.get("status"), post.get("publishing_status")
    if status == "published" or pub == "published":
        return "published"
    if pub in ("failed", "simulated"):
        return "failed"
    if status == "scheduled":
        return "scheduled"
    return "draft"


def extract_image_text(content, topic, audience):
    headline = topic.strip().title()
    sub = f"Practical insights for {audience}"
    h = re.search(r"(?ims)^\[GRAPHIC HEADLINE\]\s*(.*?)(?=^\[|\Z)", content)
    s = re.search(r"(?ims)^\[GRAPHIC SUBHEADLINE\]\s*(.*?)(?=^\[|\Z)", content)
    if h:
        headline = h.group(1).strip()
    if s:
        sub = s.group(1).strip()
    return headline.strip('"*# '), sub.strip('"*# ')


def make_image(content, topic, platform, audience, style):
    headline, sub = extract_image_text(content, topic, audience)
    path = generate_image(topic=topic, audience=audience, platform=platform,
                          style=style, brand_colors=BRAND, headline=headline,
                          subheadline=sub, extra_instructions=IMG_NOTE)
    return {"image_path": path, "image_url": upload_image(path), "image_style": style}


def image_ready():
    return not ({"Images", "Upload"} & ERR.keys())


def post_image(post):
    if post.get("image_url"):
        return post["image_url"]
    path = post.get("image_path")
    return path if path and os.path.exists(path) else None


@st.cache_resource
def start_scheduler():
    if "Publisher" in ERR:
        return None
    s = BackgroundScheduler()
    s.add_job(check_scheduled_posts, "interval", minutes=1, id="ot_pilot_checker",
              replace_existing=True, max_instances=1, coalesce=True)
    s.start()
    return s


def go(page, **prefill):
    st.session_state["page"] = page
    if prefill:
        st.session_state["prefill"] = prefill


# ---------- shared widgets ----------
def preview(post):
    c1, c2 = st.columns([1, 2])
    img = post_image(post)
    with c1:
        if img:
            st.image(img, use_container_width=True)
        else:
            st.info("No image attached.")
    with c2:
        st.caption(f"{BADGES[category(post)]} · approval: {post.get('approval_status', 'pending')}"
                   f" · publishing: {post.get('publishing_status', 'not attempted')}")
        if post.get("scheduled_at"):
            st.caption(f"Scheduled for {post['scheduled_at'].replace('T', ' ')[:16]}")
        if post.get("publishing_error"):
            st.error(post["publishing_error"])
        if post.get("rejection_reason"):
            st.warning(f"Rejected: {post['rejection_reason']}")
        st.text_area("Content", post.get("content", ""), height=300, disabled=True,
                     key=f"view_{post['id']}_{post.get('updated_at', '')}")


# ---------- pages ----------
def page_dashboard():
    st.title("🚀 OT Pilot")
    posts = get_all_content()
    counts = {k: 0 for k in BADGES}
    for p in posts:
        counts[category(p)] += 1
    cols = st.columns(4)
    for col, (k, label) in zip(cols, BADGES.items()):
        col.metric(label, counts[k])

    upcoming = sorted((p for p in posts if category(p) == "scheduled" and p.get("scheduled_at")),
                      key=lambda p: p["scheduled_at"])[:5]
    st.subheader("Upcoming")
    if not upcoming:
        st.caption("Nothing scheduled.")
    for p in upcoming:
        ok = "✔" if p.get("approval_status") == "approved" else "⏳ needs approval"
        st.write(f"**#{p['id']}** {p.get('topic')} · {p.get('platform')} · "
                 f"{p['scheduled_at'].replace('T', ' ')[:16]} · {ok}")

    failed = [p for p in posts if category(p) == "failed"]
    if failed:
        st.subheader("Needs attention")
        for p in failed:
            st.write(f"**#{p['id']}** {p.get('topic')} — {p.get('publishing_error', 'failed')}")
    waiting = [p for p in posts if p.get("approval_status", "pending") == "pending"
               and p.get("status") != "published"]
    if waiting:
        st.info(f"{len(waiting)} post(s) are waiting for review in the Library.")
    st.button("➕ New post", on_click=go, args=("Create post",), type="primary")


def page_create():
    st.title("Create post")
    need("AI")
    pre = st.session_state.get("prefill", {})
    ready = image_ready()
    with st.form("create"):
        topic = st.text_input("Topic", value=pre.get("topic", ""))
        c1, c2 = st.columns(2)
        pidx = PLATFORMS.index(pre["platform"]) if pre.get("platform") in PLATFORMS else 0
        platform = c1.selectbox("Platform", PLATFORMS, index=pidx,
                                help="Only Instagram and Facebook can be auto-published.")
        audience = c2.text_input("Target audience", value=pre.get("audience", "Small business owners"))
        c3, c4 = st.columns(2)
        tone = c3.text_input("Tone", placeholder="Professional and engaging")
        goal = c4.text_input("Goal", placeholder="Increase engagement")
        style_label = st.selectbox("Image style", list(STYLES))
        with_image = st.checkbox("Generate matching image", value=ready, disabled=not ready,
                                 help=None if ready else "Image generation or upload isn't configured - see Status.")
        submitted = st.form_submit_button("Generate", type="primary")

    if submitted:
        topic = topic.strip()
        if not topic:
            st.warning("Enter a topic first.")
        else:
            try:
                with st.status("OT Pilot is working…", expanded=True) as status:
                    status.write("Writing the caption…")
                    content = AIEngine().generate(build_content_prompt(
                        topic, platform, audience,
                        tone or "Professional and engaging", goal or "Increase engagement"))
                    if not content:
                        raise RuntimeError("Gemini returned an empty response.")
                    post = save_content(topic, platform, content)
                    extra = {"audience": audience}
                    if with_image:
                        status.write("Creating the image…")
                        try:
                            extra.update(make_image(content, topic, platform, audience, STYLES[style_label]))
                        except Exception as e:
                            st.warning(f"Image failed ({e}). The post was saved without one.")
                    update_post(post["id"], lambda p: p.update(extra))
                    status.update(label="Done", state="complete")
                st.session_state["last_created"] = post["id"]
                st.session_state.pop("prefill", None)
            except Exception as e:
                st.error(f"Generation failed: {e}")

    last = st.session_state.get("last_created")
    post = get_post(last) if last else None
    if post:
        st.success(f"Saved post #{post['id']} as a draft. Approve and schedule it in the Library.")
        preview(post)
        st.button("Open Library", on_click=go, args=("Library",))


def parse_ideas(raw):
    def field(name, text):
        m = re.search(rf"(?ims)^\W*{name}\W*:\s*(.+?)(?=^\W*(?:TOPIC|ANGLE|WHY|BEST RECOMMENDATION|REASON)\W*:|\Z)", text)
        return m.group(1).strip(" *\n") if m else ""
    blocks = re.split(r"(?im)^[#*\s]*IDEA\s+\d+[:*\s]*$", raw)[1:]
    ideas = [{"topic": field("TOPIC", b), "angle": field("ANGLE", b), "why": field("WHY", b)} for b in blocks]
    return [i for i in ideas if i["topic"]]


def page_strategist():
    st.title("Content strategist")
    need("AI")
    c1, c2, c3 = st.columns([1, 2, 1])
    platform = c1.selectbox("Platform", PLATFORMS)
    audience = c2.text_input("Target audience", "Small business owners")
    count = c3.slider("Ideas", 3, 10, 5)
    if st.button("Generate ideas", type="primary"):
        topics = sorted({p.get("topic", "").strip() for p in get_all_content() if p.get("topic", "").strip()})
        try:
            with st.spinner("Developing ideas…"):
                raw = AIEngine().generate(build_strategy_prompt(platform, audience, topics, count))
            rec = re.search(r"(?i)BEST RECOMMENDATION\W*(?:idea\s*)?(\d+)", raw or "")
            st.session_state["ideas"] = {"raw": raw, "items": parse_ideas(raw or ""),
                                         "best": int(rec.group(1)) if rec else None,
                                         "platform": platform, "audience": audience}
        except Exception as e:
            st.error(f"Could not generate ideas: {e}")

    res = st.session_state.get("ideas")
    if not res:
        return
    if not res["items"]:
        st.warning("Couldn't parse the ideas automatically. Raw output:")
        st.text(res["raw"])
        return
    for i, idea in enumerate(res["items"], 1):
        with st.container(border=True):
            st.subheader(idea["topic"] + ("  ⭐" if res["best"] == i else ""))
            if idea["angle"]:
                st.write(f"**Angle:** {idea['angle']}")
            if idea["why"]:
                st.write(f"**Why:** {idea['why']}")
            st.button("Develop this idea", key=f"dev{i}", on_click=go, args=("Create post",),
                      kwargs={"topic": idea["topic"], "platform": res["platform"],
                              "audience": res["audience"]})


def library_actions(post):
    pid = post["id"]
    cat = category(post)
    if cat == "published":
        st.caption("Published posts are read-only.")
        if post.get("published_at"):
            st.caption(f"Published {post['published_at'].replace('T', ' ')[:16]}")
        return

    t_review, t_edit, t_sched, t_img, t_more = st.tabs(["Review", "Edit", "Schedule", "Image", "More"])

    with t_review:
        c1, c2 = st.columns(2)
        if c1.button("✅ Approve", key=f"ap{pid}", type="primary"):
            def m(p):
                p["approval_status"], p["approved_at"] = "approved", now()
                p.pop("rejection_reason", None)
                if p.get("status") not in ("scheduled", "published"):
                    p["status"] = "approved"
            update_post(pid, m)
            flash(f"Post #{pid} approved.")
            st.rerun()
        reason = c2.text_input("Rejection reason (optional)", key=f"rr{pid}")
        if c2.button("Reject", key=f"rj{pid}"):
            update_post(pid, lambda p: p.update(approval_status="rejected", status="draft",
                                                rejection_reason=reason))
            flash(f"Post #{pid} rejected and returned to drafts.", "info")
            st.rerun()

    with t_edit:
        with st.form(f"edit{pid}"):
            topic = st.text_input("Topic", post.get("topic", ""))
            plats = PLATFORMS + ([post["platform"]] if post.get("platform") not in PLATFORMS else [])
            platform = st.selectbox("Platform", plats,
                                    index=plats.index(post["platform"]) if post.get("platform") in plats else 0)
            content = st.text_area("Content", post.get("content", ""), height=320,
                                   help="Keep the [CAPTION] / [HASHTAGS] tags - the publisher relies on them.")
            if st.form_submit_button("Save changes"):
                def m(p):
                    p.update(topic=topic, platform=platform, content=content,
                             updated_at=now(), approval_status="pending")
                    p.pop("approved_at", None)
                    p.pop("rejection_reason", None)
                    if p.get("status") == "approved":
                        p["status"] = "draft"
                update_post(pid, m)
                flash("Saved. Approval was reset to pending.")
                st.rerun()

    with t_sched:
        if post.get("approval_status") != "approved":
            st.warning("This post needs approval before it will publish.")
        if not post.get("image_url"):
            st.warning("No uploaded image - Instagram and Facebook posts need one.")
        d = st.date_input("Date", date.today(), min_value=date.today(), key=f"d{pid}")
        t = st.time_input("Time", (datetime.now() + timedelta(hours=1)).replace(second=0, microsecond=0).time(),
                          key=f"t{pid}")
        c1, c2 = st.columns(2)
        if c1.button("🗓️ Schedule", key=f"sc{pid}", type="primary"):
            when = datetime.combine(d, t)
            if when <= datetime.now():
                st.error("Pick a future date and time.")
            else:
                update_post(pid, lambda p: p.update(scheduled_at=when.isoformat(), status="scheduled"))
                flash(f"Post #{pid} scheduled for {when:%Y-%m-%d %H:%M}.")
                st.rerun()
        if cat == "scheduled" and c2.button("Unschedule", key=f"us{pid}"):
            def m(p):
                p.pop("scheduled_at", None)
                p["status"] = "approved" if p.get("approval_status") == "approved" else "draft"
            update_post(pid, m)
            flash("Unscheduled.", "info")
            st.rerun()
        st.divider()
        ok = st.checkbox("Publish this to the live account right now", key=f"pn_ok{pid}")
        if st.button("🚀 Publish now", key=f"pn{pid}", disabled=not ok):
            need("Publisher")
            if post.get("approval_status") != "approved":
                st.error("Approve the post first.")
            else:
                update_post(pid, lambda p: p.update(scheduled_at=now(), status="scheduled"))
                check_scheduled_posts()
                after = get_post(pid) or {}
                if category(after) == "published":
                    flash(f"Post #{pid} published.")
                else:
                    flash(after.get("publishing_error") or "Not published - check Status/logs.", "error")
                st.rerun()

    with t_img:
        img = post_image(post)
        if img:
            st.image(img, width=320)
        if not image_ready():
            st.info("Image generation/upload isn't configured - see Status.")
        elif st.button("🎨 Generate new image" if img else "🎨 Generate image", key=f"im{pid}"):
            try:
                with st.spinner("Creating image…"):
                    fields = make_image(post.get("content", ""), post.get("topic", ""),
                                        post.get("platform", "Instagram"),
                                        post.get("audience", "Small business owners"),
                                        post.get("image_style", "graphic"))
                update_post(pid, lambda p: p.update(fields))
                flash("Image updated.")
                st.rerun()
            except Exception as e:
                st.error(f"Image failed: {e}")

    with t_more:
        if post.get("publishing_status") in ("failed", "processing", "simulated"):
            st.write(f"Publishing state: **{post['publishing_status']}**")
            if st.button("🔁 Reset publishing state (allow retry)", key=f"rs{pid}"):
                def m(p):
                    for k in ("publishing_status", "publishing_error", "publishing_started_at"):
                        p.pop(k, None)
                update_post(pid, m)
                flash("Publishing state reset.", "info")
                st.rerun()
        sure = st.checkbox("Confirm delete", key=f"dc{pid}")
        if st.button("🗑️ Delete post", key=f"dl{pid}", disabled=not sure):
            save_posts([p for p in get_all_content() if str(p.get("id")) != str(pid)])
            flash(f"Post #{pid} deleted.", "info")
            st.rerun()


def page_library():
    st.title("Library")
    show_flash()
    posts = sorted(get_all_content(), key=lambda p: int(p.get("id", 0)), reverse=True)
    choice = st.radio("Show", ["All"] + [v for v in BADGES.values()], horizontal=True,
                      label_visibility="collapsed")
    if choice != "All":
        key = next(k for k, v in BADGES.items() if v == choice)
        posts = [p for p in posts if category(p) == key]
    if not posts:
        st.info("No posts here yet.")
    for p in posts:
        with st.expander(f"#{p['id']} · {p.get('topic', 'Untitled')} · {p.get('platform')} · "
                         f"{BADGES[category(p)]}"):
            preview(p)
            library_actions(p)


def page_status():
    st.title("Status")
    sched = start_scheduler()
    st.write(f"**Background publisher:** {'🟢 running (checks every minute)' if sched and sched.running else '🔴 not running'}")
    st.write(f"**Data file:** `{DATA_FILE}`")
    st.subheader("Environment variables")
    for v in ENV_VARS:
        st.write(f"{'✅' if os.getenv(v) else '❌'} `{v}`")
    if ERR:
        st.subheader("Modules that failed to load")
        for k, v in ERR.items():
            st.error(f"{k}: {v}")
    if st.button("Run publisher check now") and "Publisher" not in ERR:
        check_scheduled_posts()
        st.success("Check complete. Details are in the terminal output.")


# ---------- main ----------
sched = start_scheduler()
st.sidebar.title("🚀 OT Pilot")
st.sidebar.radio("Menu", PAGES, key="page", label_visibility="collapsed")
st.sidebar.caption("Publisher: " + ("🟢 running" if sched and sched.running else "🔴 off"))

page = st.session_state.get("page", PAGES[0])
{"Dashboard": page_dashboard, "Create post": page_create,
 "Content strategist": page_strategist, "Library": page_library,
 "Status": page_status}[page]()
