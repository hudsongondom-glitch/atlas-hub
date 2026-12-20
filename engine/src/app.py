import streamlit as st

from ask import answer
from client import CLIENT, get


def show(text):
    """Show a message. Escapes $ because Streamlit treats text between two $ signs as a maths formula."""
    st.markdown(text.replace("$", r"\$"))


st.title(CLIENT["chat"]["title"])
st.caption(get(CLIENT, "chat.caption", ""))

if "messages" not in st.session_state:
    st.session_state.messages = []

for msg in st.session_state.messages:
    with st.chat_message(msg["role"]):
        show(msg["content"])

question = st.chat_input(get(CLIENT, "chat.input_hint", "Type your question..."))
if question:
    st.session_state.messages.append({"role": "user", "content": question})
    with st.chat_message("user"):
        show(question)
    with st.chat_message("assistant"):
        with st.spinner("..."):
            reply = answer(question)
        show(reply)
    st.session_state.messages.append({"role": "assistant", "content": reply})
