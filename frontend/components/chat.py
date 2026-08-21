"""Chat transcript — diagnosis lives in the workspace, not only in bubbles."""

import streamlit as st


def render_chat(messages: list[dict]) -> None:
    if not messages:
        st.caption("Conversation history appears here after you run a diagnosis.")
        return
    for index, message in enumerate(messages):
        role = message.get("role", "assistant")
        with st.chat_message("user" if role == "user" else "assistant"):
            st.markdown(message.get("content") or "")
            meta = message.get("meta")
            if meta:
                st.caption(meta)
