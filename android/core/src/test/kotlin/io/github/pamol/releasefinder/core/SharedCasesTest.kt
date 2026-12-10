package io.github.pamol.releasefinder.core

import kotlinx.serialization.json.Json
import kotlinx.serialization.json.JsonObject
import kotlinx.serialization.json.boolean
import kotlinx.serialization.json.double
import kotlinx.serialization.json.jsonArray
import kotlinx.serialization.json.jsonObject
import kotlinx.serialization.json.jsonPrimitive
import org.junit.jupiter.api.Assertions.assertEquals
import org.junit.jupiter.api.Assertions.assertTrue
import org.junit.jupiter.params.ParameterizedTest
import org.junit.jupiter.params.provider.MethodSource
import java.io.File
import kotlin.math.hypot

/**
 * The solver on every shared case in testdata/, the same checks as
 * python/tests/test_shared_cases.py, so the two implementations agree. See
 * testdata/README.md for the format.
 */
class SharedCasesTest {

    /** One JSON file in testdata/. toString() names the test in reports. */
    class Case(val name: String, val json: JsonObject) {
        override fun toString() = name
    }

    companion object {
        /** Every case, for @MethodSource; the folder comes from core/build.gradle.kts. */
        @JvmStatic
        fun cases(): List<Case> {
            val dir = File(System.getProperty("testdata.dir") ?: error("testdata.dir is not set"))
            val files = dir.listFiles { f -> f.extension == "json" }.orEmpty().sortedBy { it.name }
            check(files.isNotEmpty()) { "no test cases in $dir" }
            return files.map { Case(it.nameWithoutExtension, Json.parseToJsonElement(it.readText()).jsonObject) }
        }

        /** The synthetic cases, whose true release position is known. */
        @JvmStatic
        fun syntheticCases(): List<Case> = cases().filter { "truth" in it.json }
    }

    private fun JsonObject.number(key: String) = getValue(key).jsonPrimitive.double

    private fun JsonObject.flag(key: String) = this[key]?.jsonPrimitive?.boolean ?: false

    private fun solve(case: JsonObject): Fix {
        val stations = case.getValue("stations").jsonArray.map { it.jsonObject }
        val options = case["options"]?.jsonObject ?: JsonObject(emptyMap())
        return locate(
            stations.map { it.number("lat") },
            stations.map { it.number("lon") },
            stations.map { it.number("slant_range_km") * 1000 },
            depthM = case.number("depth_km") * 1000,
            fitDepth = options.flag("fit_depth"),
            fitSoundSpeed = options.flag("fit_sound_speed"),
        )
    }

    /** Horizontal distance between two positions, in metres. */
    private fun distanceM(latA: Double, lonA: Double, latB: Double, lonB: Double): Double {
        val (east, north) = LocalFrame(latA, lonA).toLocal(latB, lonB)
        return hypot(east, north)
    }

    private fun distanceM(fix: Fix, point: JsonObject) =
        distanceM(fix.lat, fix.lon, point.number("lat"), point.number("lon"))

    /**
     * Whether fix and fix.alternative are at [first] and [second], in either
     * order. With ships in a line the two mirror-image fits are equally good,
     * so which one comes out as "best" is decided by rounding and may differ
     * between implementations.
     */
    private fun positionsMatch(fix: Fix, first: JsonObject, second: JsonObject, toleranceM: Double): Boolean {
        val alt = fix.alternative ?: return false
        return (distanceM(fix, first) < toleranceM && distanceM(alt, second) < toleranceM) ||
            (distanceM(fix, second) < toleranceM && distanceM(alt, first) < toleranceM)
    }

    /** Regression: the solver gives the result recorded by the Python solver. */
    @ParameterizedTest(name = "{0}")
    @MethodSource("cases")
    fun matchesExpected(case: Case) {
        val fix = solve(case.json)
        val exp = case.json.getValue("expected").jsonObject
        val tol = exp.number("tolerance_m")

        if ("alternative" in exp) {
            assertTrue(positionsMatch(fix, exp, exp.getValue("alternative").jsonObject, tol))
        } else {
            assertTrue(distanceM(fix, exp) < tol, "fix is ${distanceM(fix, exp)} m from expected")
        }
        if ("depth_km" in exp) {
            assertEquals(exp.number("depth_km") * 1000, fix.depthM, tol)
        }
        if ("sound_speed_factor" in exp) {
            assertEquals(exp.number("sound_speed_factor"), fix.soundSpeedFactor, 1e-6)
        }
        if ("warnings" in exp) {
            val sigma = case.json["options"]?.jsonObject?.get("range_sigma_m")?.jsonPrimitive?.double ?: 5.0
            val codes = geometryWarnings(fix, sigma).map { it.code }
            assertEquals(exp.getValue("warnings").jsonArray.map { it.jsonPrimitive.content }.sorted(), codes.sorted())
        }
        if ("anchor_offset_m" in exp) {
            val offset = distanceM(fix, case.json.getValue("anchor_drop").jsonObject)
            assertEquals(exp.number("anchor_offset_m"), offset, 0.1)
        }
    }

    /** Known truth: the solver lands near the true release position. */
    @ParameterizedTest(name = "{0}")
    @MethodSource("syntheticCases")
    fun closeToTruth(case: Case) {
        val fix = solve(case.json)
        val truth = case.json.getValue("truth").jsonObject
        val tol = truth.number("tolerance_m")
        val warnings = case.json.getValue("expected").jsonObject["warnings"]?.jsonArray
            ?.map { it.jsonPrimitive.content }.orEmpty()
        if ("mirror" in warnings) {
            // The truth is one of the two mirror-image fits.
            val found = listOfNotNull(fix, fix.alternative)
            assertTrue(found.minOf { distanceM(it, truth) } < tol)
        } else {
            assertTrue(distanceM(fix, truth) < tol, "fix is ${distanceM(fix, truth)} m from the truth")
        }
        val options = case.json["options"]?.jsonObject ?: JsonObject(emptyMap())
        if ("depth_km" in truth && options.flag("fit_depth")) {
            assertEquals(truth.number("depth_km") * 1000, fix.depthM, tol)
        }
    }
}
