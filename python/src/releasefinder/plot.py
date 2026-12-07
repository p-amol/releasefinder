import warnings

import cartopy.crs as ccrs
import cartopy.feature as cfeature
import matplotlib.patches as mpatches
import matplotlib.pyplot as plt
import numpy as np
import plotly.graph_objects as go


def plot_cartopy_map(
    locations, distances, estimated_position, anchor=None, show_bathymetry=False
):
    """
    Create a map visualization using cartopy.

    Args:
        locations: List of known location coordinates [(lat1, lon1), (lat2, lon2), ...]
        distances: List of measured distances from each location in km
        estimated_position: Calculated position [latitude, longitude]
        show_bathymetry: Boolean to enable ocean bathymetry

    Returns:
        Matplotlib figure
    """
    # Extract coordinates for easier plotting
    lats = [loc[0] for loc in locations]
    lons = [loc[1] for loc in locations]

    # Convert distances from km to degrees (approximate)
    # 1 degree is roughly 110km at the equator
    dist_degrees = [d / 110 for d in distances]

    # Calculate map boundaries with padding
    est_lat, est_lon = estimated_position
    max_dist_degree = max(dist_degrees)
    padding = 0.05  # Increased padding for better view

    min_lon = min(min(lons), est_lon - max_dist_degree) - padding
    max_lon = max(max(lons), est_lon + max_dist_degree) + padding
    min_lat = min(min(lats), est_lat - max_dist_degree) - padding
    max_lat = max(max(lats), est_lat + max_dist_degree) + padding

    # Create figure
    fig = plt.figure(figsize=(8, 6))
    ax = fig.add_subplot(1, 1, 1, projection=ccrs.PlateCarree())

    # Add grid and set map extent
    ax.gridlines(
        crs=ccrs.PlateCarree(),
        draw_labels=True,
        linewidth=1,
        color="gray",
        alpha=0.5,
        linestyle="--",
    )
    ax.set_extent([min_lon, max_lon, min_lat, max_lat])

    # Add map features
    ax.add_feature(cfeature.OCEAN, zorder=0)

    if show_bathymetry:
        # Add bathymetry if available
        try:
            # Using Natural Earth bathymetry
            ax.add_feature(
                cfeature.NaturalEarthFeature("physical", "bathymetry_K_200", "10m"),
                facecolor="lightblue",
                zorder=0,
            )
            ax.add_feature(
                cfeature.NaturalEarthFeature("physical", "bathymetry_J_1000", "10m"),
                facecolor="skyblue",
                zorder=0,
            )
            ax.add_feature(
                cfeature.NaturalEarthFeature("physical", "bathymetry_I_2000", "10m"),
                facecolor="steelblue",
                zorder=0,
            )
            ax.add_feature(
                cfeature.NaturalEarthFeature("physical", "bathymetry_H_3000", "10m"),
                facecolor="royalblue",
                zorder=0,
            )
            ax.add_feature(
                cfeature.NaturalEarthFeature("physical", "bathymetry_G_4000", "10m"),
                facecolor="navy",
                zorder=0,
            )
        except Exception:
            warnings.warn(
                "Bathymetry data could not be loaded. Showing basic ocean map instead.",
                stacklevel=2,
            )
            ax.stock_img()
    else:
        ax.stock_img()

    # Plot circles representing distances
    for i in range(len(locations)):
        ax.add_patch(
            mpatches.Circle(
                xy=[lons[i], lats[i]],
                radius=dist_degrees[i],
                color="red",
                alpha=0.3,
                transform=ccrs.PlateCarree(),
                zorder=30,
            )
        )

    # Plot locations and estimated position
    ax.scatter(lons, lats, s=50, c="darkred", label="Known Locations", zorder=40)
    ax.scatter(
        est_lon,
        est_lat,
        s=100,
        marker="X",
        c="black",
        label="Estimated Sensor Position",
        zorder=50,
    )
    if anchor is not None:
        ax.scatter(
            anchor[1],
            anchor[0],
            s=50,
            marker="^",
            c="yellow",
            label="Anchor drop position",
        )

    ax.legend(loc="upper right")
    plt.title("Sensor Location Triangulation Results")

    return fig


def create_plotly_3d_map(locations, distances, estimated_position):
    """
    Create a 3D visualization of the triangulation using Plotly.

    Args:
        locations: List of known location coordinates [(lat1, lon1), (lat2, lon2), ...]
        distances: List of measured distances from each location in km
        estimated_position: Calculated position [latitude, longitude]

    Returns:
        Plotly figure object
    """
    # Extract coordinates
    lats = [loc[0] for loc in locations]
    lons = [loc[1] for loc in locations]

    # Create the figure
    fig = go.Figure()

    # Add scatter points for known locations
    fig.add_trace(
        go.Scatter3d(
            x=lons,
            y=lats,
            z=[0] * len(locations),  # Place on surface
            mode="markers",
            marker={
                "size": 5,
                "color": "red",
            },
            name="Known Locations",
            text=[
                f"Location {i + 1}: ({lat:.6f}, {lon:.6f})"
                for i, (lat, lon) in enumerate(locations)
            ],
        )
    )

    # Add estimated position
    fig.add_trace(
        go.Scatter3d(
            x=[estimated_position[1]],
            y=[estimated_position[0]],
            z=[0],  # Place on surface
            mode="markers",
            marker={"size": 8, "color": "black", "symbol": "x"},
            name="Estimated Sensor Position",
        )
    )

    # Add distance spheres (simplified as circles on surface)
    for i, (lat, lon) in enumerate(locations):
        # Create circle points
        theta = np.linspace(0, 2 * np.pi, 100)

        # Convert distance to approx degrees (rough approximation)
        radius_deg = distances[i] / 110

        circle_lons = lon + radius_deg * np.cos(theta)
        circle_lats = lat + radius_deg * np.sin(theta)

        fig.add_trace(
            go.Scatter3d(
                x=circle_lons,
                y=circle_lats,
                z=[0] * len(circle_lons),
                mode="lines",
                line={"color": "red", "width": 2},
                opacity=0.5,
                name=f"Distance {i + 1}: {distances[i]:.3f} km",
                showlegend=False,
            )
        )

    # Add lines from each location to estimated position
    for i, (lat, lon) in enumerate(locations):
        fig.add_trace(
            go.Scatter3d(
                x=[lon, estimated_position[1]],
                y=[lat, estimated_position[0]],
                z=[0, 0],
                mode="lines",
                line={"color": "purple", "width": 3},
                opacity=0.7,
                name=f"Path {i + 1}",
                showlegend=False,
            )
        )

    # Set up the layout
    fig.update_layout(
        title="3D Sensor Triangulation Visualization",
        scene={
            "xaxis_title": "Longitude",
            "yaxis_title": "Latitude",
            "zaxis_title": "Elevation",
            "aspectmode": "data",
        },
        margin={"l": 0, "r": 0, "b": 0, "t": 40},
    )

    return fig
