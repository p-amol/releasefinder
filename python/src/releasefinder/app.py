# app.py
"""
Streamlit app for ocean sensor triangulation.
"""

import pandas as pd
import streamlit as st

from releasefinder.plot import create_plotly_3d_map, plot_cartopy_map
from releasefinder.triangulation import (
    find_optimal_location,
    great_circle_distance,
    horizontal_distances,
    mean_squared_error,
)


def validate_input_data(df):
    """
    Validate input dataframe columns and data.

    Args:
        df (pd.DataFrame): Input dataframe to validate

    Returns:
        pd.DataFrame: Cleaned dataframe with only valid rows
    """
    required_cols = ["Latitude", "Longitude", "Distance (km)", "Depth (km)"]

    # Check if all required columns exist
    if not all(col in df.columns for col in required_cols):
        st.error(f"CSV file must contain columns: {', '.join(required_cols)}")
        return None

    # Remove rows with NaN values
    cleaned_df = df.dropna(subset=required_cols)

    # Validate column ranges
    cleaned_df = cleaned_df[
        (cleaned_df["Latitude"].between(-90, 90))
        & (cleaned_df["Longitude"].between(-180, 180))
        & (cleaned_df["Distance (km)"] >= 0)
        & (cleaned_df["Depth (km)"] >= 0)
    ]

    return cleaned_df


def load_example_data():
    """
    Load example sensor triangulation data.

    Returns:
        pd.DataFrame: DataFrame with example locations and distances
    """
    example_locations = [
        (-0.008671, 77.375983, 4.744),
        (-0.011590, 77.350592, 4.744),
        (0.020340, 77.362718, 4.744),
    ]
    example_distances = [5.139, 5.202, 5.075]

    return pd.DataFrame(
        {
            "Latitude": [loc[0] for loc in example_locations],
            "Longitude": [loc[1] for loc in example_locations],
            "Distance (km)": example_distances,
            "Depth (km)": [loc[2] for loc in example_locations],
        }
    )


def main():
    """Main Streamlit application"""
    st.set_page_config(
        page_title="Ocean Sensor Triangulation Tool",
        page_icon="🌊",
        layout="wide",
        initial_sidebar_state="expanded",
    )

    st.title("Ocean Sensor Triangulation Tool")
    st.markdown("""
    This application helps locate an acoustic release/a sensor dropped in the ocean using triangulation
    from multiple known locations and their measured distances to the sensor.
    """)

    # Sidebar for controls and inputs
    with st.sidebar:
        st.header("Data Input")

        # Option to use example data
        use_example = st.checkbox("Use Example Data", value=True)

        if use_example:
            df = load_example_data()
        else:
            # Create empty dataframe for manual input
            df = pd.DataFrame(
                {
                    "Latitude": [None],
                    "Longitude": [None],
                    "Distance (km)": [None],
                    "Depth (km)": [None],
                }
            )

        # File uploader for CSV data
        st.subheader("Upload Data (Optional)")
        uploaded_file = st.file_uploader("Upload CSV file", type=["csv"])

        if uploaded_file is not None:
            try:
                uploaded_df = pd.read_csv(uploaded_file)
                validated_df = validate_input_data(uploaded_df)

                if validated_df is not None and not validated_df.empty:
                    df = validated_df
                elif use_example:
                    df = load_example_data()
            except Exception as e:
                st.error(f"Error loading CSV file: {e!s}")

        # Enter anchor-cut position
        anchor_checkbox = st.checkbox("Anchor-cut position")
        anchor_position = None

        if anchor_checkbox:
            anchor_lat = st.number_input(
                "Insert Latitude",
                min_value=-90.0,
                max_value=90.0,
                step=1e-7,
                format="%.6f",
                placeholder=None,
            )
            anchor_lon = st.number_input(
                "Insert Longitude",
                min_value=-180.0,
                max_value=180.0,
                step=1e-7,
                format="%.6f",
                placeholder=None,
            )
            anchor_position = [anchor_lat, anchor_lon]
        # Visualization options
        st.header("Visualization Options")
        map_type = st.radio("Select Map Type", ["Standard Map", "3D Visualization"])
        show_bathymetry = st.checkbox(
            "Show Ocean Bathymetry (Standard Map only)", value=False
        )

        # Calculate button
        calculate_pressed = st.button("Calculate Sensor Position", type="primary")

    # Data editor
    st.subheader("Location and Distance Data")
    st.markdown("Enter or edit the coordinates and distances below:")

    edited_df = st.data_editor(
        df,
        num_rows="dynamic",
        use_container_width=True,
        column_config={
            "Latitude": st.column_config.NumberColumn(
                "Latitude",
                min_value=-90.0,
                max_value=90.0,
                format="%.6f",
                help="Latitude in decimal degrees (-90 to 90)",
            ),
            "Longitude": st.column_config.NumberColumn(
                "Longitude",
                min_value=-180.0,
                max_value=180.0,
                format="%.6f",
                help="Longitude in decimal degrees (-180 to 180)",
            ),
            "Distance (km)": st.column_config.NumberColumn(
                "Distance (km)",
                min_value=0.0,
                format="%.3f",
                help="Measured slant range from this location to the sensor in kilometers",
            ),
            "Depth (km)": st.column_config.NumberColumn(
                "Depth (km)",
                min_value=0.0,
                format="%.3f",
                help="Distance between transducer and ocean bottom/Water column depth (Optional)",
            ),
        },
    )

    # Prepare data for calculation
    # Depth is optional: a blank depth means the range is already horizontal
    calculation_df = edited_df.fillna({"Depth (km)": 0.0}).dropna()

    # Check if we have at least 3 valid points
    if len(calculation_df) < 3:
        st.warning(
            "You need at least 3 valid locations with distances for accurate triangulation."
        )

    # Perform calculation when button is pressed or automatically if data is valid
    if calculate_pressed and len(calculation_df) >= 3:
        with st.spinner("Calculating optimal sensor position..."):
            try:
                # Prepare data for calculation
                locations = list(
                    zip(
                        calculation_df["Latitude"],
                        calculation_df["Longitude"],
                        strict=False,
                    )
                )
                slant_ranges = list(calculation_df["Distance (km)"])
                # Slant range -> horizontal distance using the water depth
                distances = horizontal_distances(
                    slant_ranges, list(calculation_df["Depth (km)"])
                )

                # Calculate optimal position
                result = find_optimal_location(locations, distances)

                # Display results
                st.subheader("Results")
                col1, col2 = st.columns(2)
                with col1:
                    st.metric("Estimated Latitude", f"{result[0]:.6f}°")
                with col2:
                    st.metric("Estimated Longitude", f"{result[1]:.6f}°")

                st.markdown("### Error Analysis")
                error = mean_squared_error(result, locations, distances)
                st.metric("Mean Squared Error", f"{error:.6f} km²")

                if anchor_position is not None:
                    anchor_drop_error = int(
                        great_circle_distance(
                            result[0], result[1], anchor_position[0], anchor_position[1]
                        )
                        * 1e3
                    )
                    st.metric("Anchor Drop Difference", f"{anchor_drop_error} m")

                # Create individual distance errors for each location
                error_df = pd.DataFrame(
                    {
                        "Location": [
                            f"Location {i + 1}" for i in range(len(locations))
                        ],
                        "Slant Range (km)": slant_ranges,
                        "Horizontal Distance (km)": distances,
                        "Calculated Distance (km)": [
                            great_circle_distance(result[0], result[1], lat, lon)
                            for lat, lon in locations
                        ],
                    }
                )

                error_df["Error (km)"] = (
                    error_df["Calculated Distance (km)"]
                    - error_df["Horizontal Distance (km)"]
                )
                error_df["Error (%)"] = (
                    error_df["Error (km)"] / error_df["Horizontal Distance (km)"] * 100
                ).round(2)

                st.dataframe(error_df)

                # Visualization based on selected type
                st.subheader("Visualization")
                if map_type == "Standard Map":
                    st.markdown("### Standard Map")
                    fig = plot_cartopy_map(
                        locations,
                        distances,
                        result,
                        anchor=anchor_position,
                        show_bathymetry=show_bathymetry,
                    )
                    st.pyplot(fig)
                else:  # 3D Visualization
                    st.markdown("### 3D Visualization")
                    fig = create_plotly_3d_map(locations, distances, result)
                    st.plotly_chart(fig, use_container_width=True)

                # Export options
                st.subheader("Export Results")
                result_df = pd.DataFrame(
                    {
                        "Type": ["Estimated Sensor Position"],
                        "Latitude": [result[0]],
                        "Longitude": [result[1]],
                        "MSE (km²)": [error],
                    }
                )

                csv = result_df.to_csv(index=False)
                st.download_button(
                    label="Download Results as CSV",
                    data=csv,
                    file_name="sensor_position_results.csv",
                    mime="text/csv",
                )

            except Exception as e:
                st.error(f"Error in calculation: {e!s}")
                st.error("Please check your input data and try again.")

    # Information section
    with st.expander("About This Tool"):
        st.markdown("""
        ### How It Works

        This tool uses trilateration and optimization to find the most likely position
        of a sensor dropped in the ocean. The algorithm:

        1. Takes multiple known locations and their distances to the sensor
        2. Uses the Haversine formula to calculate great-circle distances on Earth
        3. Employs numerical optimization to find the position that minimizes the error
           between measured and calculated distances
        4. Visualizes the result using interactive maps and plots

        ### Tips for Accurate Results

        - Use at least 3 different measurement locations for reliable triangulation
        - Ensure distance measurements are as accurate as possible
        - Distribute measurement locations around the area where the sensor might be
        - Check the error analysis to verify the quality of the solution

        ### Use Cases

        - Locating underwater sensors, buoys, or equipment
        - Oceanic research and exploration
        - Search and rescue operations at sea
        - Marine geology and underwater archaeology
        """)


def entry_point():
    """Entry point for the application"""
    main()


if __name__ == "__main__":
    entry_point()
