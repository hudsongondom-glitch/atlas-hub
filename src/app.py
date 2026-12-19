import streamlit as st

from ask import answer


def show(text):
    """Show a message. Escapes $ because Streamlit treats text between two $ signs as a maths formula."""
    st.markdown(text.replace("$", r"\$"))


st.title("Mufaro Motors assistant")
st.caption("Demo for a fictional business. All prices are samples.")

if "messages" not in st.session_state:
    st.session_state.messages = []

for msg in st.session_state.messages:
    with st.chat_message(msg["role"]):
        show(msg["content"])

question = st.chat_input("Ask in English or Shona...")
if question:
    st.session_state.messages.append({"role": "user", "content": question})
    with st.chat_message("user"):
        show(question)
    with st.chat_message("assistant"):
        with st.spinner("..."):
            reply = answer(question)
        show(reply)
    st.session_state.messages.append({"role": "assistant", "content": reply})
