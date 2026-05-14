package com.fridgemate.mobile

import android.content.Context
import org.json.JSONObject

class OfflineCache(context: Context) {
    private val preferences = context.getSharedPreferences("fridgemate_cache", Context.MODE_PRIVATE)

    fun saveSummary(summary: MobileSummary) {
        val payload = JSONObject(
            mapOf(
                "inventory_count" to summary.inventoryCount,
                "use_soon_count" to summary.useSoonCount,
                "needs_review_count" to summary.needsReviewCount
            )
        )
        preferences.edit().putString("summary", payload.toString()).apply()
    }

    fun loadSummary(): MobileSummary? {
        val payload = preferences.getString("summary", null) ?: return null
        val row = JSONObject(payload)
        return MobileSummary(
            inventoryCount = row.optInt("inventory_count", 0),
            useSoonCount = row.optInt("use_soon_count", 0),
            needsReviewCount = row.optInt("needs_review_count", 0)
        )
    }
}
