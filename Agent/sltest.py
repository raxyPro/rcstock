import streamlit as st

st.set_page_config(page_title="Demo Navigation", layout="wide")

pages = {
    "Home": lambda: st.write("Home"),
    "Dashboard": lambda: st.write("Dashboard"),
    "About": lambda: st.write("About"),
}

st.sidebar.title("Navigation")
page = st.sidebar.selectbox("Go to", list(pages.keys()), format_func=lambda x: x)

st.title(page)
pages[page]()