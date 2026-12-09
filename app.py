import streamlit as st
import time

num = st.slider(2,1,7)
@st.cache_data(ttl = 10)
def square_data(num):
    time.sleep(2)
    return num**2

st.text(square_data(num))
st.text("Hello")