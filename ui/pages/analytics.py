"""
Analytics page - Measured performance of the model in use
"""

import streamlit as st

from src.detection.detector import CUSTOM_MODEL, NAMES, active_model, load_model
from ui import theme
from ui.components.report import show_report


def render():
    theme.page_header("Analytics", "How the model in use did on recordings it had never heard.")
    bundle = load_model()
    report, names = bundle["report"], {**NAMES, **bundle.get("names", {})}

    if active_model() == CUSTOM_MODEL:
        theme.message("Your own model", f"Trained {report['trained']} on {report['training_recordings']} recordings.", "happy", "go")
    else:
        theme.message("Trained and tested on real track",
                      "Four runs over 2.5 km of one line, recorded inside a train. Each stretch was scored by a model that "
                      "had heard neither that place nor that run. It hears ripples only, not cracks or bad welds.", "listen", "note")

    st.subheader("Held-out recordings")
    show_report(report, names)

    st.markdown("---")
    st.subheader("Detection History")
    theme.message("No history yet", "Detections are not stored yet, so there is nothing to list.", "sleep")
