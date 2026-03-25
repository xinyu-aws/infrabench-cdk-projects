import streamlit as st

st.title("Simple Streamlit App")

name = st.text_input("What's your name?")
age = st.number_input("How old are you?", min_value=0, max_value=120)

if st.button("Submit"):
    st.write(f"Hello {name}! You are {age} years old.")

    if age < 18:
        st.write("You are a minor.")
    else:
        st.write("You are an adult.")