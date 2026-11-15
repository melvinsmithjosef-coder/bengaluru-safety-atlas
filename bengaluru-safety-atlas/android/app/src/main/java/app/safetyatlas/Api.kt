package app.safetyatlas

import android.content.Context
import kotlinx.coroutines.Dispatchers
import kotlinx.coroutines.withContext
import kotlinx.serialization.json.*
import okhttp3.OkHttpClient
import okhttp3.Request
import java.io.File
import java.io.IOException
import java.util.concurrent.TimeUnit

/** Fetches JSON from the API; keeps the last good response on disk so the map still opens offline. */
class Repository(ctx: Context, private val base: String = BuildConfig.API_BASE_URL.trim().trimEnd('/')) {
    private val cacheDir = File(ctx.cacheDir, "api").apply { mkdirs() }
    private val client = OkHttpClient.Builder().callTimeout(20, TimeUnit.SECONDS)
        .cache(okhttp3.Cache(File(ctx.cacheDir, "http"), 20L * 1024 * 1024))   // honours the server's ETag: unchanged data costs no download
        .build()
    val json = Json { ignoreUnknownKeys = true }
    /** True when the last request failed and a saved copy was used instead. */
    @Volatile var fromCache = false

    private suspend fun raw(path: String): String = withContext(Dispatchers.IO) {
        val f = File(cacheDir, path.hashCode().toString())
        try {
            client.newCall(Request.Builder().url(base + path).build()).execute().use { r ->
                if (!r.isSuccessful) throw IOException("Server returned ${r.code}")
                r.body!!.string().also { f.writeText(it); fromCache = false }
            }
        } catch (e: IOException) {
            if (f.exists()) f.readText().also { fromCache = true } else throw e
        }
    }

    suspend fun areas(layer: String, year: Int? = null): Pair<Meta, List<AreaShape>> {
        val resp = json.decodeFromString<AreasResponse>(raw("/v1/areas?layer=$layer" + (year?.let { "&year=$it" } ?: "")))
        return resp.meta to resp.features.map { AreaShape(it.properties, rings(it.geometry)) }
    }
    suspend fun detail(id: String) = json.decodeFromString<AreaDetail>(raw("/v1/areas/$id"))
    suspend fun infra(kinds: Set<String>, n: Double, s: Double, e: Double, w: Double) =
        json.decodeFromString<InfraResponse>(raw("/v1/infrastructure?south=$s&west=$w&north=$n&east=$e&kind=${kinds.joinToString(",")}")).points
    suspend fun hotspots(year: Int?) =
        json.decodeFromString<HotspotResponse>(raw("/v1/hotspots" + (year?.let { "?year=$it" } ?: ""))).hotspots
    suspend fun stations() = json.decodeFromString<StationsResponse>(raw("/v1/stations")).features.flatMap { rings(it.geometry) }
    suspend fun compare(layer: String, start: Int, end: Int) =
        json.decodeFromString<CompareResponse>(raw("/v1/compare?layer=$layer&start=$start&end=$end"))
    suspend fun sources() = json.decodeFromString<List<Source>>(raw("/v1/sources"))

    private fun rings(g: JsonElement): List<List<Pair<Double, Double>>> {
        val o = g.jsonObject
        val coords = o["coordinates"]?.jsonArray ?: return emptyList()
        val polys = if (o["type"]?.jsonPrimitive?.content == "MultiPolygon") coords.map { it.jsonArray } else listOf(coords)
        // Outer ring of each polygon only; GeoJSON order is [lng, lat].
        return polys.mapNotNull { p -> p.firstOrNull()?.jsonArray?.map { it.jsonArray[1].jsonPrimitive.double to it.jsonArray[0].jsonPrimitive.double } }
    }
}
