# triangulation.py
"""
Core functions for ocean sensor triangulation.
"""

import math
import numpy as np
from scipy.optimize import minimize


def great_circle_distance(lat1, lon1, lat2, lon2):
    """
    Calculate the great-circle distance between two points on Earth.

    Args:
        lat1, lon1: Coordinates of the first point (in degrees)
        lat2, lon2: Coordinates of the second point (in degrees)

    Returns:
        Distance between the points in kilometers
    """
    # Convert degrees to radians
    phi1 = math.radians(lat1)
    lambda1 = math.radians(lon1)
    phi2 = math.radians(lat2)
    lambda2 = math.radians(lon2)

    # delta_lambda = math.fabs(lambda2 - lambda1)
    #
    # first_pow = math.pow(math.cos(phi2) * math.sin(delta_lambda), 2.0)
    # second_pow = math.pow(
    #     math.cos(phi1) * math.sin(phi2)
    #     - math.sin(phi1) * math.cos(phi2) * math.cos(delta_lambda),
    #     2.0,
    # )
    #
    # numerator = math.sqrt(first_pow + second_pow)
    # denominator = math.sin(phi1) * math.sin(phi2) + math.cos(phi1) * math.cos(
    #     phi2
    # ) * math.cos(delta_lambda)
    #
    # central_angle = math.atan2(numerator, denominator)

    # Haversine formula - more efficient implementation
    delta_lambda = lambda2 - lambda1

    a = (
        math.sin((phi2 - phi1) / 2) ** 2
        + math.cos(phi1) * math.cos(phi2) * math.sin(delta_lambda / 2) ** 2
    )
    c = 2 * math.atan2(math.sqrt(a), math.sqrt(1 - a))

    # Earth's mean radius in kilometers
    R = 6371.009
    return R * c


def horizontal_distances(slant_ranges, depths):
    """
    Convert acoustic slant ranges to horizontal (surface) distances.

    The transducer measures the straight-line range to the sensor on the
    seafloor; the horizontal distance is sqrt(slant^2 - depth^2).

    Args:
        slant_ranges: Measured slant ranges in km
        depths: Water-column depths in km (0 means the range is already horizontal)

    Returns:
        List of horizontal distances in km

    Raises:
        ValueError: If any depth is greater than its slant range
    """
    bad_rows = [
        i + 1 for i, (s, d) in enumerate(zip(slant_ranges, depths)) if d > s
    ]
    if bad_rows:
        raise ValueError(
            "Depth is greater than the measured distance in row(s) "
            + ", ".join(str(r) for r in bad_rows)
        )
    return [math.sqrt(s**2 - d**2) for s, d in zip(slant_ranges, depths)]


def mean_squared_error(x, locations, distances):
    """
    Calculate mean squared error between calculated and measured distances.

    Args:
        x: Estimated coordinates [latitude, longitude]
        locations: List of known location coordinates [(lat1, lon1), (lat2, lon2), ...]
        distances: List of measured distances from each location

    Returns:
        Mean squared error of distance calculations
    """
    squared_errors = []

    for location, distance in zip(locations, distances):
        calc_distance = great_circle_distance(x[0], x[1], location[0], location[1])
        squared_errors.append((calc_distance - distance) ** 2)

    return sum(squared_errors) / len(distances)


def find_optimal_location(locations, distances):
    """
    Find the optimal location that minimizes the distance error.

    Args:
        locations: List of known location coordinates [(lat1, lon1), (lat2, lon2), ...]
        distances: List of measured distances from each location

    Returns:
        Optimal coordinates [latitude, longitude]
    """
    # Use the closest measurement point as initial guess
    # min_distance_idx = np.argmin(distances)
    # initial_location = locations[min_distance_idx]
    min_distance = float("inf")
    closest_location = None
    ii = 0
    for member in distances:
        if member < min_distance:
            min_distance = member
            closest_location = locations[ii]
        ii += 1

    initial_location = closest_location

    # Use optimization to find the best location
    result = minimize(
        mean_squared_error,
        initial_location,
        args=(locations, distances),
        method="L-BFGS-B",
        options={"ftol": 1e-5, "maxiter": 1e7},
    )

    if not result.success:
        raise ValueError("Optimization failed: " + result.message)

    return result.x
