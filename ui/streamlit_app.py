"""Streamlit UI: tabs Ask / Fix / Explain. Start with MOCKS. (Owner: C)"""
import streamlit as st

API_URL = "http://localhost:8000"
USE_MOCKS = True

st.title("QueryMind")
ask, fix, explain = st.tabs(["Ask", "Fix", "Explain"])
with ask:
    st.text_input("Your question")
with fix:
    st.text_area("Broken SQL")
with explain:
    st.text_area("SQL to explain")
