package com.fridgemate.mobile

import android.content.ContentResolver
import android.net.Uri
import org.json.JSONArray
import org.json.JSONObject
import java.io.BufferedOutputStream
import java.io.OutputStreamWriter
import java.net.HttpURLConnection
import java.net.URL

data class MobileInventoryItem(
    val id: String,
    val name: String,
    val location: String,
    val status: String,
    val confirmed: Boolean
)

data class MobileAlert(
    val id: String,
    val title: String,
    val message: String,
    val level: String
)

data class MobileRecipe(
    val id: String,
    val name: String,
    val score: Int
)

data class MobileSummary(
    val inventoryCount: Int,
    val useSoonCount: Int,
    val needsReviewCount: Int
)

data class MobileLocation(
    val value: String,
    val label: String
)

class FridgemateApi(private val serverUrl: String) {
    fun health(): Boolean {
        val response = request("GET", "/health")
        return JSONObject(response).optBoolean("ok", false)
    }

    fun alerts(): List<MobileAlert> {
        val rows = JSONArray(request("GET", "/alerts"))
        return List(rows.length()) { index ->
            val row = rows.getJSONObject(index)
            MobileAlert(
                id = row.getString("id"),
                title = row.getString("title"),
                message = row.getString("message"),
                level = row.getString("level")
            )
        }
    }

    fun inventory(): List<MobileInventoryItem> {
        val rows = JSONArray(request("GET", "/inventory"))
        return List(rows.length()) { index ->
            val row = rows.getJSONObject(index)
            MobileInventoryItem(
                id = row.getString("id"),
                name = row.getString("name"),
                location = row.getString("location"),
                status = row.getString("status"),
                confirmed = row.getBoolean("confirmed")
            )
        }
    }

    fun recipes(): List<MobileRecipe> {
        val rows = JSONArray(request("GET", "/recipes/suggestions"))
        return List(rows.length()) { index ->
            val row = rows.getJSONObject(index)
            val recipe = row.getJSONObject("recipe")
            MobileRecipe(
                id = recipe.getString("id"),
                name = recipe.getString("name"),
                score = (row.getDouble("score") * 100).toInt()
            )
        }
    }

    fun caregiverSummary(): MobileSummary {
        val row = JSONObject(request("GET", "/caregiver/summary"))
        return MobileSummary(
            inventoryCount = row.optInt("inventory_count", 0),
            useSoonCount = row.optInt("use_soon_count", 0),
            needsReviewCount = row.optInt("needs_confirmation_count", 0)
        )
    }

    fun confirmItem(id: String) {
        request("PATCH", "/inventory/$id", JSONObject(mapOf("confirmed" to true)).toString())
    }

    fun locations(): List<MobileLocation> {
        val row = JSONObject(request("GET", "/config/profile"))
        val rows = row.optJSONArray("manual_upload_locations") ?: JSONArray()
        return List(rows.length()) { index ->
            val location = rows.getJSONObject(index)
            MobileLocation(
                value = location.getString("value"),
                label = location.getString("label")
            )
        }
    }

    fun uploadManualPhotos(contentResolver: ContentResolver, uris: List<Uri>, location: String): Int {
        if (uris.isEmpty()) return 0
        val boundary = "FridgemateBoundary${System.currentTimeMillis()}"
        val base = serverUrl.trimEnd('/')
        val connection = URL("$base/manual/photos").openConnection() as HttpURLConnection
        connection.requestMethod = "POST"
        connection.connectTimeout = 8000
        connection.readTimeout = 15000
        connection.doOutput = true
        connection.setRequestProperty("Accept", "application/json")
        connection.setRequestProperty("Content-Type", "multipart/form-data; boundary=$boundary")

        BufferedOutputStream(connection.outputStream).use { output ->
            output.write("--$boundary\r\n".toByteArray())
            output.write("Content-Disposition: form-data; name=\"location\"\r\n\r\n".toByteArray())
            output.write(location.toByteArray())
            output.write("\r\n".toByteArray())
            uris.forEachIndexed { index, uri ->
                val name = "${location}_${index + 1}.jpg"
                output.write("--$boundary\r\n".toByteArray())
                output.write("Content-Disposition: form-data; name=\"files\"; filename=\"$name\"\r\n".toByteArray())
                output.write("Content-Type: image/jpeg\r\n\r\n".toByteArray())
                contentResolver.openInputStream(uri)?.use { input -> input.copyTo(output) }
                output.write("\r\n".toByteArray())
            }
            output.write("--$boundary--\r\n".toByteArray())
        }

        val status = connection.responseCode
        val stream = if (status in 200..299) connection.inputStream else connection.errorStream
        val text = stream.bufferedReader().use { it.readText() }
        if (status !in 200..299) error(text.ifBlank { "HTTP $status" })
        return JSONObject(text).optInt("uploaded", uris.size)
    }

    private fun request(method: String, path: String, body: String? = null): String {
        val base = serverUrl.trimEnd('/')
        val connection = URL("$base$path").openConnection() as HttpURLConnection
        connection.requestMethod = method
        connection.connectTimeout = 5000
        connection.readTimeout = 8000
        connection.setRequestProperty("Accept", "application/json")
        if (body != null) {
            connection.doOutput = true
            connection.setRequestProperty("Content-Type", "application/json")
            OutputStreamWriter(connection.outputStream).use { writer -> writer.write(body) }
        }
        val status = connection.responseCode
        val stream = if (status in 200..299) connection.inputStream else connection.errorStream
        val text = stream.bufferedReader().use { it.readText() }
        if (status !in 200..299) error(text.ifBlank { "HTTP $status" })
        return text
    }
}
