package app.safetyatlas

import kotlinx.serialization.SerialName
import kotlinx.serialization.Serializable
import kotlinx.serialization.json.JsonElement

@Serializable data class Meta(
    @SerialName("latest_data_date") val latestDataDate: String? = null,
    @SerialName("method_version") val methodVersion: String = "",
    val synthetic: Boolean = false,
    val periods: List<Int> = emptyList(),
    val limitations: List<String> = emptyList(),
)

@Serializable data class AreaProps(
    @SerialName("area_id") val areaId: String,
    val name: String,
    @SerialName("ward_no") val wardNo: Int? = null,
    val zone: String,
    val score: Double? = null,
    val confidence: String = "none",
    val coverage: Double = 0.0,
)

@Serializable data class Feature(val properties: AreaProps, val geometry: JsonElement)
@Serializable data class AreasResponse(val meta: Meta, val features: List<Feature>)

@Serializable data class Indicator(val label: String, val value: Double? = null)

@Serializable data class LayerDetail(
    val zone: String,
    val score: Double? = null,
    val confidence: String = "none",
    val coverage: Double = 0.0,
    val stability: Double? = null,
    @SerialName("latest_data") val latestData: String? = null,
    @SerialName("rate_per_100k") val ratePer100k: Double? = null,
    @SerialName("city_rate_per_100k") val cityRatePer100k: Double? = null,
    val explanation: String = "",
    val indicators: List<Indicator> = emptyList(),
)

@Serializable data class AreaDetail(
    @SerialName("area_id") val areaId: String,
    val name: String,
    @SerialName("ward_no") val wardNo: Int? = null,
    val population: Int? = null,
    val infrastructure: Map<String, Int> = emptyMap(),
    val layers: Map<String, LayerDetail> = emptyMap(),
    val history: Map<String, Map<String, HistoryPoint>> = emptyMap(),
)

@Serializable data class HistoryPoint(val zone: String, val score: Double? = null, val confidence: String = "none")

@Serializable data class Source(
    val id: String, val name: String, val publisher: String = "", val url: String = "",
    val licence: String = "", val resolution: String = "", val published: String = "",
)

@Serializable data class InfraPoint(val k: String, val n: String = "", val lat: Double, val lng: Double)
@Serializable data class InfraResponse(val points: List<InfraPoint> = emptyList(), val truncated: Boolean = false)
@Serializable data class Hotspot(val label: String, val lat: Double, val lng: Double, val year: Int, val fatal: Int, val grievous: Int, val minor: Int, val weight: Double)
@Serializable data class HotspotResponse(val hotspots: List<Hotspot> = emptyList())
@Serializable data class StationFeature(val geometry: JsonElement)
@Serializable data class StationsResponse(val features: List<StationFeature> = emptyList())

@Serializable data class Change(
    @SerialName("area_id") val areaId: String, val name: String,
    @SerialName("from") val fromZone: String, @SerialName("to") val toZone: String,
    @SerialName("score_change") val scoreChange: Double,
)
@Serializable data class CompareResponse(val changes: List<Change> = emptyList(), val note: String = "")

/** One drawable area: rings are lists of LatLng pairs (lat, lng). */
data class AreaShape(val props: AreaProps, val rings: List<List<Pair<Double, Double>>>)
