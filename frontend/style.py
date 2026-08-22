"""Console CSS. Hides Streamlit's stacked white run overlay."""

CONSOLE_CSS = """
<style>
  .block-container { padding-top: 1.1rem; max-width: 1440px; }
  div[data-testid="stMetric"] {
    background: #fff; border: 1px solid #d5dee6; border-radius: 10px; padding: 0.6rem 0.8rem;
  }
  .fhc-banner {
    background: linear-gradient(90deg, #12263A 0%, #1F4E79 60%, #1F7A6B 100%);
    color: #F4F1EA; padding: 1rem 1.2rem; border-radius: 12px; margin-bottom: 1rem;
  }
  .fhc-banner h1 { color: #F4F1EA; font-size: 1.45rem; margin: 0; }
  .fhc-banner p { margin: 0.25rem 0 0 0; opacity: 0.9; }

  /* Keep the last painted frame visible. Default Streamlit dims the page
     (and st.spinner stacks a second white veil) while the script is running. */
  .stApp,
  [data-testid="stAppViewContainer"],
  [data-testid="stMain"],
  [data-testid="stMainBlockContainer"],
  section.main,
  .main,
  .stMain,
  .stMainBlockContainer {
    opacity: 1 !important;
    filter: none !important;
  }
  div[data-testid="stSpinner"],
  .stSpinner,
  [data-testid="stStatusWidget"],
  [data-testid="stSkeleton"] {
    display: none !important;
  }

  .fhc-loading {
    border: 1px solid #1F4E79;
    background: #ffffff;
    border-radius: 12px;
    padding: 1.15rem 1.25rem;
  }
  .fhc-loading h3 {
    margin: 0 0 0.35rem 0;
    color: #12263A;
    font-size: 1.15rem;
  }
  .fhc-loading p { margin: 0; color: #3d4f5f; }
  .fhc-loading ol { margin: 0.65rem 0 0 1.2rem; color: #12263A; }
  .fhc-bar {
    height: 7px;
    background: #E4EBF1;
    border-radius: 99px;
    overflow: hidden;
    margin-top: 0.9rem;
  }
  .fhc-bar > span {
    display: block;
    height: 100%;
    width: 38%;
    border-radius: 99px;
    background: linear-gradient(90deg, #1F4E79, #1F7A6B);
    animation: fhc-slide 1.15s ease-in-out infinite;
  }
  @keyframes fhc-slide {
    0% { transform: translateX(-110%); }
    100% { transform: translateX(280%); }
  }
</style>
"""
