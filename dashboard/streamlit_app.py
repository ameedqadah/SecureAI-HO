"""Inspect saved SecureAI-HO experiments."""

import json
import os
from pathlib import Path

import altair as alt
import pandas as pd
import streamlit as st


st.set_page_config(page_title="SecureAI-HO", page_icon=":material/cell_tower:", layout="wide")
ROOT = Path(os.environ.get("SECUREAI_ARTIFACT_ROOT", Path(__file__).resolve().parents[1]))
DATA_FILES = ("manifest.json", "runs.csv", "measurements.csv", "outcomes.csv")
CASES = {
    "secure": "Verified credential",
    "secure-unprovisioned": "Missing credential",
    "secure-invalid-key": "Mismatched credential",
}


def read_dataset(directory):
    manifest = json.loads((directory / "manifest.json").read_text(encoding="utf-8"))
    if manifest["schema_version"] != 1:
        raise ValueError("Unsupported telemetry schema.")
    runs = pd.read_csv(directory / "runs.csv").set_index("run_id")
    if not runs.index.is_unique:
        raise ValueError("Duplicate run IDs.")
    measurements = pd.read_csv(directory / "measurements.csv")
    outcomes = pd.read_csv(directory / "outcomes.csv")
    events = measurements.merge(outcomes, on="event_id", validate="one_to_one")
    if len(events) != len(measurements) or len(events) != len(outcomes):
        raise ValueError("Measurement and decision event IDs differ.")
    if len(runs) != manifest["runs"] or len(events) != manifest["measurement_rows"]:
        raise ValueError("Dataset dimensions differ from the manifest.")
    if set(events["run_id"]) != set(runs.index) or runs.empty:
        raise ValueError("Measurements do not cover the saved runs.")
    events["time_s"] = events["time_ns"] / 1e9
    events["decision"] = events["allowed"].map({0: "Reject", 1: "Allow"})
    if events["decision"].isna().any():
        raise ValueError("Invalid decision value.")
    return runs, events.sort_values("time_ns")


def report_view(filenames, heading, render, key):
    path = next(
        (ROOT / "results" / "runs" / name for name in filenames
         if (ROOT / "results" / "runs" / name).is_file()),
        None,
    )
    with st.container(border=True):
        st.subheader(heading)
        if path is None:
            st.caption("No report found in results/runs.")
            return
        try:
            content = path.read_bytes()
            render(json.loads(content))
        except (ValueError, KeyError, TypeError, OSError) as exc:
            st.error(f"Could not read {path.name}: {exc}")
            return
        st.download_button(
            "Download report", content, path.name, "application/json", key=key,
            icon=":material/download:", on_click="ignore",
        )


def render_ml(report):
    st.caption("Radio-only credential experiment · held-out test split")
    columns = ["roc_auc", "accuracy", "precision", "recall", "f1", "false_positive_rate"]
    metrics = pd.DataFrame.from_dict(report["credential_metrics"], orient="index")
    st.dataframe(
        metrics[columns].rename(columns={
            "roc_auc": "ROC-AUC", "accuracy": "Accuracy", "precision": "Precision", "recall": "Recall",
            "f1": "F1", "false_positive_rate": "False-positive rate",
        }),
    )
    with st.expander("Held-out scores and Random Forest explanations"):
        shap_values = pd.Series(report["random_forest_mean_absolute_shap"], name="Mean absolute SHAP")
        st.bar_chart(shap_values, horizontal=True)
        st.dataframe(pd.json_normalize(report["test_events"], sep=" / "), hide_index=True)


def render_behavior(report):
    st.caption("Synthetic behavior windows · scores are evaluated offline")
    rows = []
    for label, key in (("Isolation Forest", "isolation_forest"), ("Report count", "report_rate_baseline")):
        result = report[key]
        held_out = result["by_family"][report["held_out_family"]]
        benign = [result["by_family"][family] for family in ("routine", "benign_burst")]
        rows.append({
            "Model": label,
            "ROC-AUC vs benign bursts": result["unknown_vs_benign_burst_roc_auc"],
            "Held-out windows flagged": f'{held_out["flagged"]} / {held_out["total"]}',
            "Benign windows flagged": f'{sum(x["flagged"] for x in benign)} / {sum(x["total"] for x in benign)}',
        })
    st.dataframe(pd.DataFrame(rows), hide_index=True)


def render_pqc(report):
    st.caption(f'{report["payload_bytes"]}-byte HPKE payload · local microbenchmark')
    st.dataframe(pd.DataFrame([
        {
            "Suite": name,
            "Envelope bytes": suite["envelope_bytes"],
            "Key generation (µs)": suite["recipient_keygen"]["wall_mean_us"],
            "Encrypt + decrypt (µs)": suite["encrypt_decrypt"]["wall_mean_us"],
        }
        for name, suite in report["hpke"].items()
    ]), hide_index=True)


def replay(run, events, dataset_name, run_id):
    st.subheader("Run replay")
    if len(events) > 1:
        count = st.slider(
            "Reports shown", 1, len(events), len(events), key=f"replay-{dataset_name}-{run_id}"
        )
        events = events.head(count)
    latest = events.iloc[-1]
    st.caption(
        f'Latest visible report · {latest["time_s"]:.3f} s · '
        f'gNB {latest["source_cell_id"]} → gNB {latest["target_cell_id"]} · '
        f'{latest["decision"]}'
    )
    radio = events.rename(columns={"source_rsrp_range": "Source", "target_rsrp_range": "Target"})
    series = radio.melt(
        id_vars="time_s", value_vars=["Source", "Target"], var_name="Cell", value_name="RSRP range"
    )
    chart = alt.Chart(series).mark_line(point=True).encode(
        x=alt.X("time_s:Q", title="Simulation time (s)"),
        y=alt.Y("RSRP range:Q", scale=alt.Scale(zero=False)),
        color=alt.Color("Cell:N", scale=alt.Scale(domain=["Source", "Target"], range=["#66B5FF", "#50D6BA"])),
        tooltip=[alt.Tooltip("time_s:Q", format=".3f", title="Time (s)"), "Cell:N", "RSRP range:Q"],
    ).properties(height=260)
    st.altair_chart(chart)
    headings = {
        "time_s": "Time (s)", "target_cell_id": "Target gNB",
        "decision": "Gate decision", "verification_reason": "Verification",
        "ground_truth": "Fixture label",
    }
    st.dataframe(events[list(headings)].rename(columns=headings), hide_index=True)
    st.download_button(
        "Download visible events", events.to_csv(index=False), f"{dataset_name}-{run_id}-events.csv",
        "text/csv", icon=":material/download:", on_click="ignore",
    )
    denied = events.loc[events["allowed"] == 0]
    if not denied.empty:
        st.download_button(
            "Download denial report", denied.to_csv(index=False),
            f"{dataset_name}-{run_id}-denials.csv", "text/csv",
            icon=":material/download:", on_click="ignore",
        )
    st.caption(f'Run summary · {run["completions"]} completed from {run["starts"]} RRC handover starts')


st.title("SecureAI-HO")
st.caption("5G NR handover experiment monitor")
with st.sidebar:
    view = st.radio("View", ["Simulation runs", "Research results"])

if view == "Research results":
    report_view(("phase7-negative-control.json",), "Credential classification", render_ml, "ml")
    report_view(("phase7-behavior-pilot-final.json", "phase7-behavior-pilot.json"),
                "Held-out behavior", render_behavior, "behavior")
    report_view(("phase9-pqc.json",), "Post-quantum benchmark", render_pqc, "pqc")
else:
    generated = ROOT / "datasets" / "generated"
    datasets = {
        folder.name: folder
        for folder in sorted(generated.glob("*"), reverse=True)
        if all((folder / name).is_file() for name in DATA_FILES)
    }
    if not datasets:
        st.info("No complete simulation dataset found. Generate one with datasets/generate.py.")
        st.stop()

    dataset_name = st.sidebar.selectbox("Dataset", list(datasets))
    try:
        runs, events = read_dataset(datasets[dataset_name])
    except (ValueError, KeyError, OSError) as exc:
        st.error(f"Could not read {dataset_name}: {exc}")
        st.stop()

    def run_label(run_id):
        entry = runs.loc[run_id]
        return f'{run_id} · {CASES.get(entry["scenario"], entry["scenario"])} · {entry["speed_mps"]} m/s'

    run_id = st.sidebar.selectbox("Recorded run", list(runs.index), format_func=run_label)
    run = runs.loc[run_id]
    selected_events = events.loc[events["run_id"] == run_id]
    st.header(CASES.get(run["scenario"], run["scenario"]))
    st.caption(f'{run_id} · {run["split"].capitalize()} split · RNG run {run["rng_run"]} · {run["speed_mps"]} m/s')
    with st.container(horizontal=True):
        st.metric("Final serving gNB", int(run["final_cell_id"]), border=True)
        st.metric("UDP received / sent", f'{run["rx_packets"]} / {run["tx_packets"]}', border=True)
        st.metric("After handover", int(run["rx_after_handover"]), border=True)
        st.metric("Gate denials", int((selected_events["allowed"] == 0).sum()), border=True)

    with st.container(border=True):
        replay(run, selected_events, dataset_name, run_id)
    with st.expander("Dataset run summaries"):
        traffic = runs.groupby("scenario")[["rx_packets", "tx_packets"]].sum()
        delivery = (
            (traffic["rx_packets"] / traffic["tx_packets"])
            .rename("UDP delivery fraction")
            .rename(index=CASES)
        )
        st.bar_chart(delivery, horizontal=True)
        st.dataframe(runs.reset_index(), hide_index=True)
        st.download_button(
            "Download run summaries", runs.to_csv(), f"{dataset_name}-runs.csv", "text/csv",
            icon=":material/download:", on_click="ignore",
        )
