import streamlit as st
import Agent.agent_pf_op as apf
import Agent.srv_config as ac

st.set_page_config(page_title="Portfolio Review", layout="wide")
st.markdown(ac.streamlit_custom_css, unsafe_allow_html=True)

st.subheader("Portfolio P/L — Streamlit")
df = apf.getpf()
cols = ['brk', 'ic', 'name', 'qty', 'avg', 'ltp', 'inv', 'pl', 'plper', 'ldt']
df = df[cols].copy()

# Create a navigation bar using selectbox
brk_options = {
    "Rampal": "ic-73",
    "Rita": "ic-95",
    "SBI": "sbi",
    "Dhan": "Dhan",
    "ZeroDha": "ZeroD"
}

with st.sidebar:
    selected_label = st.selectbox("Select Broker", list(brk_options.keys()))
selected_brk = brk_options[selected_label]

df_selected = df[df['brk'] == selected_brk]

st.subheader(selected_label)
st.dataframe(df_selected, use_container_width=True, height=400)

print("ac.streamlit_custom_css:", ac.streamlit_custom_css)
