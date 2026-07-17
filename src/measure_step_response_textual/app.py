"""Textual TUI for NI-DCPower step response measurement.

This module provides the primary interactive example for configuring and
running the same step-response measurement flow as the plotext proof of concept.
"""

from __future__ import annotations

from dataclasses import dataclass
from typing import Iterable

import nimodinst
from hightime import timedelta
from nidcpower import (
    ApertureTimeUnits,
    MeasureWhen,
    OutputFunction,
    Session,
    SourceMode,
    TransientResponse,
)
from textual import work
from textual.app import App, ComposeResult
from textual.containers import Container, Horizontal, Vertical, VerticalScroll
from textual.widgets import Button, Input, Label, Select, Static
from textual_plotext import PlotextPlot

# Local defaults mirror the proof-of-concept values while keeping this app standalone.
DEFAULT_RESOURCE_NAME = "SMU2"
DEFAULT_CHANNEL_NUMBER = 0
DEFAULT_VOLTAGE_LEVEL_1 = 0.0
DEFAULT_VOLTAGE_LEVEL_2 = 1.0
DEFAULT_VOLTAGE_LEVEL_RANGE = max(DEFAULT_VOLTAGE_LEVEL_1, DEFAULT_VOLTAGE_LEVEL_2)
DEFAULT_CURRENT_LIMIT = 0.01
DEFAULT_CURRENT_LIMIT_RANGE = DEFAULT_CURRENT_LIMIT
DEFAULT_APERTURE_TIME = 0.0
DEFAULT_MEASUREMENT_RECORD_LENGTH = 2000
DEFAULT_TRANSIENT_RESPONSE = TransientResponse.NORMAL
NIDCPPOWER_DRIVER_NAME = "nidcpower"


@dataclass(frozen=True)
class StepResponseConfig:
    """Measurement configuration captured from the sidebar controls."""

    resource_name: str
    channel_number: int
    voltage_level_1: float
    voltage_level_2: float
    voltage_level_range: float
    current_limit: float
    current_limit_range: float
    aperture_time: float
    measurement_record_length: int
    transient_response: TransientResponse


class StepResponseTextualApp(App[None]):
    """Run a NI-DCPower step response and render results in a Textual TUI."""

    CSS_PATH = "app.tcss"
    TITLE = "NI-DCPower Step Response"
    SUB_TITLE = "Textual Primary Example"

    def __init__(self) -> None:
        """Initialize app state used by startup resource discovery."""
        super().__init__()
        self._resource_names: list[str] = []

    def compose(self) -> ComposeResult:
        """Compose the full application layout and controls."""
        with Horizontal(id="app-layout"):
            sidebar = Vertical(id="sidebar")
            sidebar.border_title = " Configuration "
            with sidebar:
                with VerticalScroll(id="controls"):
                    with Horizontal(classes="control-row"):
                        yield Label("Resource Name", classes="control-label")
                        yield Select[str](
                            [("Discovering...", Select.BLANK)],
                            value=Select.BLANK,
                            id="resource-name",
                        )
                        yield Static("", classes="control-unit")

                    with Horizontal(classes="control-row"):
                        yield Label("Channel Number", classes="control-label")
                        yield Input(value=str(DEFAULT_CHANNEL_NUMBER), id="channel-number")
                        yield Static("", classes="control-unit")

                    with Horizontal(classes="control-row"):
                        yield Label("Voltage Level 1", classes="control-label")
                        yield Input(value=str(DEFAULT_VOLTAGE_LEVEL_1), id="voltage-level-1")
                        yield Static("V", classes="control-unit")

                    with Horizontal(classes="control-row"):
                        yield Label("Voltage Level 2", classes="control-label")
                        yield Input(value=str(DEFAULT_VOLTAGE_LEVEL_2), id="voltage-level-2")
                        yield Static("V", classes="control-unit")

                    with Horizontal(classes="control-row"):
                        yield Label("Voltage Level Range", classes="control-label")
                        yield Input(
                            value=str(DEFAULT_VOLTAGE_LEVEL_RANGE),
                            id="voltage-level-range",
                        )
                        yield Static("V", classes="control-unit")

                    with Horizontal(classes="control-row"):
                        yield Label("Current Limit", classes="control-label")
                        yield Input(value=str(DEFAULT_CURRENT_LIMIT), id="current-limit")
                        yield Static("A", classes="control-unit")

                    with Horizontal(classes="control-row"):
                        yield Label("Current Limit Range", classes="control-label")
                        yield Input(
                            value=str(DEFAULT_CURRENT_LIMIT_RANGE),
                            id="current-limit-range",
                        )
                        yield Static("A", classes="control-unit")

                    with Horizontal(classes="control-row"):
                        yield Label("Aperture Time", classes="control-label")
                        yield Input(value=str(DEFAULT_APERTURE_TIME), id="aperture-time")
                        yield Static("s", classes="control-unit")

                    with Horizontal(classes="control-row"):
                        yield Label("Record Length", classes="control-label")
                        yield Input(
                            value=str(DEFAULT_MEASUREMENT_RECORD_LENGTH),
                            id="measurement-record-length",
                        )
                        yield Static("pts", classes="control-unit")

                    with Horizontal(classes="control-row"):
                        yield Label("Transient Response", classes="control-label")
                        yield Select[str](
                            self._transient_response_options(),
                            value=DEFAULT_TRANSIENT_RESPONSE.name,
                            id="transient-response",
                        )
                        yield Static("", classes="control-unit")

                with Container(id="run-area"):
                    yield Static("Status: idle", id="status")
                    with Horizontal(id="button-row"):
                        yield Button("Quit", id="quit", variant="error")
                        yield Button("Run", id="run", variant="success")

            with Vertical(id="plots"):
                voltage_plot = PlotextPlot(id="voltage-plot")
                voltage_plot.border_title = "Voltage Step Response"
                yield voltage_plot

                current_plot = PlotextPlot(id="current-plot")
                current_plot.border_title = "Current Step Response"
                yield current_plot

    def on_mount(self) -> None:
        """Populate resource selector from NI-ModInst once on startup."""
        self._initialize_resource_selector()

    def _initialize_resource_selector(self) -> None:
        """Load NI-DCPower resources and configure selector/run-state."""
        selector = self.query_one("#resource-name", Select)
        run_button = self.query_one("#run", Button)

        resource_names, discovery_error = self._discover_resource_names()
        self._resource_names = resource_names

        if resource_names:
            selector.set_options([(name, name) for name in resource_names])
            default_resource = DEFAULT_RESOURCE_NAME if DEFAULT_RESOURCE_NAME in resource_names else resource_names[0]
            selector.value = default_resource
            run_button.disabled = False
            self._set_status(f"Status: ready ({len(resource_names)} resource(s) found)")
            return

        selector.set_options([("No NI-DCPower resources found", Select.BLANK)])
        selector.value = Select.BLANK
        run_button.disabled = True

        if discovery_error:
            self._set_status(f"Status: no resources found ({discovery_error})")
            return
        self._set_status("Status: no resources found")

    def _discover_resource_names(self) -> tuple[list[str], str | None]:
        """Query NI-ModInst for NI-DCPower device names used by nidcpower.Session."""
        try:
            with nimodinst.Session(NIDCPPOWER_DRIVER_NAME) as session:
                resource_names: set[str] = set()
                # nimodinst 1.4.9 returns an iterator object without __iter__.
                device_iterator = session.__iter__()
                while True:
                    try:
                        device = next(device_iterator)
                    except StopIteration:
                        break
                    if device.device_name:
                        resource_names.add(device.device_name)

                sorted_resource_names = sorted(resource_names)
            return sorted_resource_names, None
        except Exception as exc:  # noqa: BLE001
            return [], str(exc)

    def on_button_pressed(self, event: Button.Pressed) -> None:
        """Handle run requests from the sidebar action button."""
        if event.button.id == "quit":
            self.exit()
            return
        if event.button.id != "run":
            return

        try:
            config = self._read_config()
        except ValueError as exc:
            self._set_status(f"Status: invalid configuration ({exc})")
            return

        self.query_one("#run", Button).disabled = True
        self._set_status("Status: running measurement...")
        self._run_and_render(config)

    @work(thread=True)
    def _run_and_render(self, config: StepResponseConfig) -> None:
        """Execute the measurement in a background thread and update both plots."""
        try:
            time_axis, voltage_step, current_step = self._measure_step_response(config)
            self.call_from_thread(self._render_plots, time_axis, voltage_step, current_step)
        except Exception as exc:  # noqa: BLE001
            self.call_from_thread(self._set_status, f"Status: failed ({exc})")
        else:
            self.call_from_thread(self._set_status, f"Status: success ({len(time_axis)} points)")
        finally:
            self.call_from_thread(self._set_run_button_disabled, False)

    def _read_config(self) -> StepResponseConfig:
        """Parse and validate sidebar control values into a typed config object."""
        resource_name = self.query_one("#resource-name", Select).value
        if resource_name is Select.BLANK:
            raise ValueError("resource name is required")

        transient_response_name = self.query_one("#transient-response", Select).value
        if transient_response_name is Select.BLANK:
            raise ValueError("transient response is required")

        measurement_record_length = self._parse_int("#measurement-record-length")
        if measurement_record_length <= 0:
            raise ValueError("measurement record length must be greater than zero")

        return StepResponseConfig(
            resource_name=str(resource_name),
            channel_number=self._parse_int("#channel-number"),
            voltage_level_1=self._parse_float("#voltage-level-1"),
            voltage_level_2=self._parse_float("#voltage-level-2"),
            voltage_level_range=self._parse_float("#voltage-level-range"),
            current_limit=self._parse_float("#current-limit"),
            current_limit_range=self._parse_float("#current-limit-range"),
            aperture_time=self._parse_float("#aperture-time"),
            measurement_record_length=measurement_record_length,
            transient_response=TransientResponse[str(transient_response_name)],
        )

    def _measure_step_response(
        self,
        config: StepResponseConfig,
    ) -> tuple[list[float], list[float], list[float]]:
        """Run the NI-DCPower acquisition flow and return time/voltage/current data."""
        channel_resource_name = f"{config.resource_name}/{config.channel_number}"
        with Session(channel_resource_name, reset=True) as session:
            session.source_mode = SourceMode.SEQUENCE
            session.output_function = OutputFunction.DC_VOLTAGE
            session.configure_aperture_time(config.aperture_time, ApertureTimeUnits.SECONDS)
            session.voltage_level_range = config.voltage_level_range
            session.current_limit = config.current_limit
            session.current_limit_range = config.current_limit_range
            session.transient_response = config.transient_response
            session.source_delay = 0.0
            session.measure_record_length = config.measurement_record_length
            session.measure_when = MeasureWhen.AUTOMATICALLY_AFTER_SOURCE_COMPLETE

            values = [
                config.voltage_level_1,
                config.voltage_level_1,
                config.voltage_level_2,
            ]
            source_delays = [0.0, 0.0, 0.0]
            session.set_sequence(values, source_delays)

            session.commit()
            record_delta_time = session.measure_record_delta_time
            session.initiate()

            fetch_count = config.measurement_record_length * len(values)
            timeout = timedelta(seconds=(fetch_count * record_delta_time.total_seconds() + 5.0))

            voltage_data, current_data, _ = session._fetch_multiple(timeout, fetch_count)
            voltage_step = voltage_data[config.measurement_record_length :]
            current_step = current_data[config.measurement_record_length :]
            time_axis = [i * record_delta_time.total_seconds() for i in range(len(voltage_step))]

        return time_axis, voltage_step, current_step

    def _render_plots(
        self,
        time_axis: list[float],
        voltage_step: list[float],
        current_step: list[float],
    ) -> None:
        """Redraw voltage and current traces using textual-plotext widgets."""
        voltage_plot = self.query_one("#voltage-plot", PlotextPlot)
        voltage_plt = voltage_plot.plt
        voltage_plt.clear_figure()
        voltage_plt.plot(time_axis, voltage_step, marker="fhd", color="green", label="Voltage")
        voltage_plt.title("Voltage Step Response")
        voltage_plt.xlabel("Time (s)")
        voltage_plot.refresh()

        current_plot = self.query_one("#current-plot", PlotextPlot)
        current_plt = current_plot.plt
        current_plt.clear_figure()
        current_plt.plot(time_axis, current_step, marker="fhd", color="red", label="Current")
        current_plt.title("Current Step Response")
        current_plt.xlabel("Time (s)")
        current_plot.refresh()

    def _set_run_button_disabled(self, disabled: bool) -> None:
        """Enable or disable the run button from any thread via call_from_thread."""
        self.query_one("#run", Button).disabled = disabled

    def _set_status(self, text: str) -> None:
        """Update the sidebar status line with a concise run message."""
        self.query_one("#status", Static).update(text)

    def _parse_int(self, input_id: str) -> int:
        """Parse an integer from an Input widget by selector id."""
        value = self.query_one(input_id, Input).value.strip()
        try:
            return int(value)
        except ValueError as exc:
            raise ValueError(f"{input_id} expects an integer") from exc

    def _parse_float(self, input_id: str) -> float:
        """Parse a float from an Input widget by selector id."""
        value = self.query_one(input_id, Input).value.strip()
        try:
            return float(value)
        except ValueError as exc:
            raise ValueError(f"{input_id} expects a number") from exc

    def _transient_response_options(self) -> Iterable[tuple[str, str]]:
        """Return Select options for all supported transient response enum names."""
        return [(member.name, member.name) for member in TransientResponse]


def main() -> None:
    """Run the Textual step response application."""
    app = StepResponseTextualApp()
    app.run()


if __name__ == "__main__":
    main()
