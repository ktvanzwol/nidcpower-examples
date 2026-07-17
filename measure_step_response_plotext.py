"""Plotext proof-of-concept for NI-DCPower step response measurement."""

import plotext as plt
from hightime import timedelta
from nidcpower import (
    ApertureTimeUnits,
    MeasureWhen,
    OutputFunction,
    Session,
    SourceMode,
    TransientResponse,
)

RESOURCE_NAME = "SMU2"
CHANNEL_NUMBER = 0
VOLTAGE_LEVEL_1 = 0.0
VOLTAGE_LEVEL_2 = 1.0
VOLTAGE_LEVEL_RANGE = max(VOLTAGE_LEVEL_1, VOLTAGE_LEVEL_2)
CURRENT_LIMIT = 0.01
CURRENT_LIMIT_RANGE = CURRENT_LIMIT
# Use 0 for smallest aperture time supported by the SMU
# (highest time resolution).
APERTURE_TIME = 0.0
MEASUREMENT_RECORD_LENGTH = 2000
TRANSIENT_RESPONSE = TransientResponse.NORMAL


def main():
    """Configure NI-DCPower, measure the step response, and render plotext charts."""
    channel_resource_name = f"{RESOURCE_NAME}/{CHANNEL_NUMBER}"
    with Session(channel_resource_name, reset=True) as session:
        session.source_mode = SourceMode.SEQUENCE
        session.output_function = OutputFunction.DC_VOLTAGE
        session.configure_aperture_time(APERTURE_TIME, ApertureTimeUnits.SECONDS)
        session.voltage_level_range = VOLTAGE_LEVEL_RANGE
        session.current_limit = CURRENT_LIMIT
        session.current_limit_range = CURRENT_LIMIT_RANGE
        session.transient_response = TRANSIENT_RESPONSE
        session.source_delay = 0.0
        session.measure_record_length = MEASUREMENT_RECORD_LENGTH
        session.measure_when = MeasureWhen.AUTOMATICALLY_AFTER_SOURCE_COMPLETE

        # Create a sequence of voltage levels to apply
        values = [
            # Duplicate the first voltage level so the SMU starts
            # at the initial voltage level.
            VOLTAGE_LEVEL_1,
            VOLTAGE_LEVEL_1,
            VOLTAGE_LEVEL_2,
        ]
        source_delays = [0.0, 0.0, 0.0]  # No delay between voltage levels
        session.set_sequence(values, source_delays)

        # Initiate the measurement
        session.commit()
        record_delta_time = session.measure_record_delta_time
        print(f"Configured record delta time: {record_delta_time.total_seconds()} seconds")
        session.initiate()

        fetch_count = MEASUREMENT_RECORD_LENGTH * len(values)
        timeout = timedelta(seconds=(fetch_count * record_delta_time.total_seconds() + 5.0))

        voltage_data, current_data, _ = session._fetch_multiple(timeout, fetch_count)
        voltage_step = voltage_data[MEASUREMENT_RECORD_LENGTH:]
        current_step = current_data[MEASUREMENT_RECORD_LENGTH:]
        time_axis = [i * record_delta_time.total_seconds() for i in range(len(voltage_step))]

        plt.clear_figure()  # to clear the figure
        plt.theme("pro")  # to apply a theme
        plt.subplots(1, 2)  # to create subplots
        subplt_width = (plt.terminal_width() or 80) // 2
        vplt = plt.subplot(1, 1)
        cplt = plt.subplot(1, 2)

        vplt.plotsize(subplt_width, None)  # to set the size of the plot
        vplt.plot(time_axis, voltage_step, marker="fhd", color="green", label="Voltage")
        vplt.title("Voltage Step Response")  # to apply a title
        vplt.xlabel("Time (s)")  # to apply x-axis label

        cplt.plotsize(subplt_width, None)  # to set the size of the plot
        cplt.plot(time_axis, current_step, marker="fhd", color="red", label="Current")
        cplt.title("Current Step Response")  # to apply a title
        cplt.xlabel("Time (s)")  # to apply x-axis label

        plt.show()  # to finally plot


if __name__ == "__main__":
    main()
