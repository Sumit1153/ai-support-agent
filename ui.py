"""Streamlit screens: chat for customers, approvals for managers."""
import os

import requests
import streamlit as st

API = os.getenv("API_URL", "http://localhost:8000")
st.set_page_config(page_title="Support agent", page_icon="💬")


def call(method: str, path: str, **kwargs):
    headers = {"Authorization": f"Bearer {st.session_state.get('token', '')}"}
    try:
        response = requests.request(method, API + path, headers=headers, timeout=90, **kwargs)
    except requests.RequestException:
        st.error("Cannot reach the API. Is it running?")
        st.stop()
    if response.status_code == 401 and path != "/login":
        st.session_state.clear()
        st.rerun()
    if not response.ok:
        detail = response.json().get("detail") if "json" in response.headers.get("content-type", "") else None
        # FastAPI sends a list when a field is invalid, and a string for our own errors.
        st.error(detail if isinstance(detail, str) else "Please check the values you entered.")
        return None
    return response.json()


def login_page():
    st.title("Support agent")
    with st.form("login"):
        email = st.text_input("Email", "asha@example.com")
        password = st.text_input("Password", type="password", help="Demo password: demo1234")
        if st.form_submit_button("Log in"):
            user = call("POST", "/login", json={"email": email, "password": password})
            if user:
                st.session_state.update(user)
                st.rerun()
    st.caption("Demo accounts: asha@example.com, ravi@example.com, manager@example.com. Password: demo1234")


def customer_page():
    st.title("How can we help?")
    st.caption("Try: show my orders · where is order 2 · refund order 1, it is damaged")
    for message in call("GET", "/messages") or []:
        st.chat_message(message["role"]).write(message["content"])
    if text := st.chat_input("Type your question"):
        st.chat_message("user").write(text)
        with st.chat_message("assistant"), st.spinner("Checking..."):
            result = call("POST", "/chat", json={"text": text})
            if result:
                st.write(result["answer"])


def manager_page():
    st.title("Refund approvals")
    refunds_tab, log_tab = st.tabs(["Refunds", "Agent log"])
    with refunds_tab:
        refunds = call("GET", "/refunds") or []
        if not refunds:
            st.info("No refund requests yet. Log in as Asha and ask for one.")
        for r in refunds:
            with st.container(border=True):
                st.write(f"**{r['item']}** · ₹{r['amount_paise'] / 100:,.2f} · {r['customer']} · order {r['order_id']}")
                st.text(f"Reason: {r['reason']}")
                if r["status"] != "pending":
                    st.caption(f"Already {r['status']}")
                    continue
                yes, no = st.columns(2)
                if yes.button("Approve", key=f"yes{r['id']}", type="primary"):
                    if call("POST", f"/refunds/{r['id']}/decision", json={"approve": True}):
                        st.rerun()
                if no.button("Reject", key=f"no{r['id']}"):
                    if call("POST", f"/refunds/{r['id']}/decision", json={"approve": False}):
                        st.rerun()
    with log_tab:
        st.caption("Every tool the agent used, newest first.")
        st.dataframe(call("GET", "/steps") or [])


if "token" not in st.session_state:
    login_page()
else:
    st.sidebar.write(f"Logged in as **{st.session_state['name']}**")
    if st.sidebar.button("Log out"):
        st.session_state.clear()
        st.rerun()
    manager_page() if st.session_state["role"] == "manager" else customer_page()
