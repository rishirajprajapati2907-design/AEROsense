import streamlit as st
from services.authentication import (
    init_auth_session,
    is_authenticated,
    get_current_user,
    logout_user,
)


def render_auth_page():
    init_auth_session()

    if is_authenticated():
        user = get_current_user() or "User"
        st.success(f"Logged in as {user}")
        if st.button("Logout", key="auth_logout_btn"):
            logout_user()
            st.rerun()
        return

    st.subheader("AEROsense Sign In")
    with st.form("aerosense_login_form"):
        username = st.text_input("Username / Email")
        password = st.text_input("Password", type="password")
        submitted = st.form_submit_button("Sign In", type="primary")

    if submitted:
        if username.strip() and password.strip():
            st.session_state["authenticated"] = True
            st.session_state["auth_user"] = username.strip()
            st.session_state["user"] = username.strip()
            st.session_state["public_nav"] = "home"
            st.rerun()
        else:
            st.error("Please enter both username and password.")
