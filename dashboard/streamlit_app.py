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
ACCENT = "#8B5CF6"
SECONDARY = "#A1A1AA"
DECISIONS = {
    "Allow": ("Allowed", "green", ":material/check_circle:"),
    "Reject": ("Rejected", "red", ":material/block:"),
}

# Streamlit owns the controls, focus rings and responsive grid. The keyed
# surfaces below provide card fills and the compact serving/candidate readout.
st.html(Path(__file__).with_name("monitor.css"))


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
    with st.container(border=True, key=f"report_{key}"):
        st.subheader(heading)
        if path is None:
            st.warning("No saved report found in results/runs.", icon=":material/folder_off:")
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
        st.bar_chart(shap_values, horizontal=True, color=ACCENT, alt="Mean absolute SHAP by radio feature")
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
    table = pd.DataFrame(rows)
    for column in ("Held-out windows flagged", "Benign windows flagged"):
        table[column] = table[column].map(lambda count: [count])
    st.dataframe(table, hide_index=True, column_config={
        column: st.column_config.MultiselectColumn(color="orange")
        for column in ("Held-out windows flagged", "Benign windows flagged")
    }, alt="Offline anomaly scores and flag counts by model")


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


def radio_chart(events):
    radio = events.rename(columns={"source_rsrp_range": "Source", "target_rsrp_range": "Target"})
    series = radio.melt(
        id_vars="time_s", value_vars=["Source", "Target"], var_name="Cell", value_name="RSRP range"
    )
    colors = alt.Scale(domain=["Source", "Target"], range=[SECONDARY, ACCENT])
    base = alt.Chart(series).encode(
        tooltip=[alt.Tooltip("time_s:Q", format=".3f", title="Time (s)"), "Cell:N", "RSRP range:Q"],
    )
    if len(events) == 1:
        # One timestamp supports a comparison of two measured levels.
        base = base.encode(
            y=alt.Y("Cell:N", title=None, sort=["Source", "Target"], axis=alt.Axis(ticks=False)),
            x=alt.X("RSRP range:Q", title="RSRP range index", scale=alt.Scale(domain=[0, 97])),
        )
        bars = base.mark_bar(size=16, cornerRadiusEnd=3).encode(
            color=alt.Color("Cell:N", scale=colors, legend=None))
        labels = base.mark_text(align="right", dx=-6, color="#09090B", fontWeight="bold").encode(
            text="RSRP range:Q")
        chart = (bars + labels).properties(height=130)
    else:
        chart = base.mark_line(strokeWidth=2.5, point=alt.OverlayMarkDef(filled=True, size=60)).encode(
            x=alt.X("time_s:Q", title="Simulation time (s)", scale=alt.Scale(zero=False)),
            y=alt.Y("RSRP range:Q", title="RSRP range index", scale=alt.Scale(zero=False)),
            color=alt.Color("Cell:N", scale=colors, legend=alt.Legend(title=None, orient="top")),
            strokeDash=alt.StrokeDash("Cell:N", legend=None),
        ).properties(height=185)
    st.altair_chart(chart.configure_axis(gridColor="#27272A", labelColor=SECONDARY,
                                         titleColor=SECONDARY).configure_view(stroke=None),
                    width="stretch", alt="Recorded source and target RSRP range indices")


def replay(run, events, dataset_name, run_id):
    total = len(events)
    st.subheader("Measurement replay")
    if total > 1:
        count = st.slider("Reports shown", 1, total, total, key=f"replay-{dataset_name}-{run_id}")
        events = events.head(count)
    latest = events.iloc[-1]
    signal, gate = st.columns([1.65, 1], gap="small")
    with signal.container(border=True, key="radio_panel", height="stretch"):
        st.subheader("Radio measurements")
        st.caption(f'{len(events)} of {total} reports · through {latest["time_s"]:.3f} s')
        radio_chart(events)
    with gate.container(border=True, key="gate_panel", height="stretch"):
        st.subheader("Latest gate decision")
        label, color, icon = DECISIONS[latest["decision"]]
        st.badge(label, color=color, icon=icon)
        st.html(f"""
            <div class="cell-route">
              <div><small>Serving cell</small><strong>gNB {int(latest["source_cell_id"])}</strong></div>
              <span aria-hidden="true">→</span>
              <div><small>Candidate cell</small><strong>gNB {int(latest["target_cell_id"])}</strong></div>
            </div>""")
        st.caption(f'Verification · {latest["verification_reason"].replace("_", " ")}')
        st.caption(f'Full run · {run["completions"]} completed / {run["starts"]} RRC starts')
    st.subheader("Decision log")
    headings = {
        "time_s": "Time (s)", "target_cell_id": "Target gNB",
        "decision": "Gate decision", "verification_reason": "Verification",
        "ground_truth": "Fixture label",
    }
    table = events[list(headings)].rename(columns=headings)
    table["Gate decision"] = table["Gate decision"].map(lambda d: [DECISIONS[d][0]])
    st.dataframe(table, hide_index=True, row_height=36, column_config={
        "Time (s)": st.column_config.NumberColumn(format="%.3f"),
        "Gate decision": st.column_config.MultiselectColumn(
            options=["Allowed", "Rejected"], color=["green", "red"]),
    }, alt="Security decisions for the visible reports")
    with st.container(horizontal=True):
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


def reference_view():
    st.badge("Recorded simulation", icon=":material/history:", color="violet")
    st.title("Three-gNB reference")
    path = ROOT / "reports" / "evidence" / "phase14-reference.json"
    if not path.is_file():
        st.info("No recorded three-cell reference found.")
        return
    cases = json.loads(path.read_text(encoding="utf-8"))["cases"]
    case = st.sidebar.selectbox("Reference case", list(cases))
    data = cases[case]["events"]
    if data["rrc_link_failure"]:
        last = data["rrc_connection"][-1]
        st.caption(f'Recorded link failures: {len(data["rrc_link_failure"])} · '
                   f'Last connection established on gNB {last["cell_id"]} at {last["time_s"]} s')
    radio = pd.DataFrame(data["a3_neighbour"])
    report_id = st.selectbox("A3 report", radio["report"].unique())
    rows = radio[radio["report"] == report_id]
    sample = rows.iloc[0]
    positions = [dict(label=f'gNB {p["cell"]}', x=float(p["x"]), y=float(p["y"]))
                 for p in data["gnb_position"]]
    positions.append(dict(label="UE", x=float(sample["ue_x"]), y=float(sample["ue_y"])))
    st.caption(f'Simulation time {int(sample["time_ns"]) / 1e9:.6f} s · serving gNB {sample["source"]}')
    nodes = alt.Chart(pd.DataFrame(positions)).encode(
        x=alt.X("x:Q", title="X (m)", scale=alt.Scale(padding=35)),
        y=alt.Y("y:Q", title="Y (m)", scale=alt.Scale(padding=22)),
        tooltip=["label:N", "x:Q", "y:Q"])
    st.altair_chart((nodes.mark_point(filled=True, size=110, color=ACCENT) +
                     nodes.mark_text(dy=-15, color="#F4F4F5").encode(text="label:N")).properties(height=200),
                    width="stretch", alt="Recorded gNB positions and UE position at the selected report")
    st.subheader("Radio-eligible neighbours")
    st.dataframe(rows[["cell", "rsrp_range", "serving_rsrp_range"]].rename(columns={
        "cell": "Candidate gNB", "rsrp_range": "Candidate RSRP index",
        "serving_rsrp_range": "Serving RSRP index"}), hide_index=True)
    st.subheader("Recorded transactions")
    decisions = pd.DataFrame(data["security_decision"])
    terminal = pd.DataFrame(data["network_auth"])
    joined = decisions.merge(terminal[["transaction_id", "elapsed_us"]], on="transaction_id",
                             validate="one_to_one")
    completed = {row["transaction_id"] for row in data["handover_complete"]}
    joined["RRC completed"] = joined["transaction_id"].isin(completed)
    st.dataframe(joined[["transaction_id", "target_cell_id", "policy_action", "reason",
                         "elapsed_us", "verification_host_us", "RRC completed"]], hide_index=True)


with st.sidebar:
    st.markdown("## :violet[:material/shield_lock:] SecureAI-HO")
    st.caption("5G NR handover research")
    st.divider()
    view = st.radio("View", ["Simulation runs", "Three-gNB reference", "Research results"])

if view == "Three-gNB reference":
    reference_view()
elif view == "Research results":
    st.badge("Offline research", icon=":material/science:", color="violet")
    st.title("Research results")
    report_view(("phase7-negative-control.json",), "Credential classification", render_ml, "ml")
    report_view(("phase7-behavior-pilot-final.json", "phase7-behavior-pilot.json"),
                "Held-out behavior", render_behavior, "behavior")
    report_view(("phase9-pqc.json",), "Post-quantum benchmark", render_pqc, "pqc")
else:
    st.badge("Recorded simulation", icon=":material/history:", color="violet")
    st.title("Handover monitor")
    generated = ROOT / "datasets" / "generated"
    datasets = {
        folder.name: folder
        for folder in sorted(generated.glob("*"), reverse=True)
        if all((folder / name).is_file() for name in DATA_FILES)
    }
    if not datasets:
        st.info("No complete simulation dataset found. Generate one with datasets/generate.py.")
        st.stop()

    st.sidebar.divider()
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
    st.caption(f'{run_id} · {CASES.get(run["scenario"], run["scenario"])} · '
               f'{run["split"].capitalize()} split · RNG run {run["rng_run"]} · {run["speed_mps"]} m/s')
    denials = int((selected_events["allowed"] == 0).sum())
    with st.grid(4, min_column_width=145, gap="small"):
        for key, label, value, icon in (
            ("cell", "Final serving gNB", int(run["final_cell_id"]), "cell_tower"),
            ("udp", "UDP received / sent", f'{run["rx_packets"]} / {run["tx_packets"]}', "swap_vert"),
            ("after", "Packets after handover", int(run["rx_after_handover"]), "route"),
            ("denied" if denials else "clear", "Gate denials", denials, "shield"),
        ):
            with st.container(border=True, key=f"kpi_{key}"):
                st.metric(label, value, icon=f":material/{icon}:")

    replay(run, selected_events, dataset_name, run_id)
    with st.expander("Dataset run summaries"):
        traffic = runs.groupby("scenario")[["rx_packets", "tx_packets"]].sum()
        delivery = (
            (traffic["rx_packets"] / traffic["tx_packets"])
            .rename("UDP delivery fraction")
            .rename(index=CASES)
        )
        st.bar_chart(delivery, horizontal=True, color=ACCENT, alt="UDP delivery fraction by credential scenario")
        st.dataframe(runs.reset_index(), hide_index=True)
        st.download_button(
            "Download run summaries", runs.to_csv(), f"{dataset_name}-runs.csv", "text/csv",
            icon=":material/download:", on_click="ignore",
        )
