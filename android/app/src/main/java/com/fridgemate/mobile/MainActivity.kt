package com.fridgemate.mobile

import android.os.Bundle
import android.os.Build
import android.Manifest
import androidx.activity.compose.rememberLauncherForActivityResult
import androidx.activity.ComponentActivity
import androidx.activity.result.PickVisualMediaRequest
import androidx.activity.result.contract.ActivityResultContracts
import androidx.activity.compose.setContent
import androidx.compose.foundation.layout.Arrangement
import androidx.compose.foundation.layout.Column
import androidx.compose.foundation.layout.Row
import androidx.compose.foundation.layout.fillMaxSize
import androidx.compose.foundation.layout.fillMaxWidth
import androidx.compose.foundation.layout.padding
import androidx.compose.foundation.rememberScrollState
import androidx.compose.foundation.verticalScroll
import androidx.compose.material3.Button
import androidx.compose.material3.Card
import androidx.compose.material3.MaterialTheme
import androidx.compose.material3.OutlinedTextField
import androidx.compose.material3.Text
import androidx.compose.runtime.Composable
import androidx.compose.runtime.getValue
import androidx.compose.runtime.mutableStateOf
import androidx.compose.runtime.remember
import androidx.compose.runtime.setValue
import androidx.compose.ui.Modifier
import androidx.compose.ui.platform.LocalContext
import androidx.compose.ui.unit.dp
import kotlinx.coroutines.Dispatchers
import kotlinx.coroutines.launch
import kotlinx.coroutines.withContext
import androidx.compose.runtime.rememberCoroutineScope

class MainActivity : ComponentActivity() {
    override fun onCreate(savedInstanceState: Bundle?) {
        super.onCreate(savedInstanceState)
        NotificationHelper(this).ensureChannel()
        if (Build.VERSION.SDK_INT >= Build.VERSION_CODES.TIRAMISU) {
            requestPermissions(arrayOf(Manifest.permission.POST_NOTIFICATIONS), 1001)
        }
        setContent {
            MaterialTheme {
                FridgemateApp()
            }
        }
    }
}

@Composable
fun FridgemateApp() {
    var serverUrl by remember { mutableStateOf("http://fridgemate.local:8000") }
    var status by remember { mutableStateOf("Not paired") }
    var alerts by remember { mutableStateOf(emptyList<MobileAlert>()) }
    var inventory by remember { mutableStateOf(emptyList<MobileInventoryItem>()) }
    var recipes by remember { mutableStateOf(emptyList<MobileRecipe>()) }
    var summary by remember { mutableStateOf(MobileSummary(0, 0, 0)) }
    val scope = rememberCoroutineScope()
    val context = LocalContext.current

    fun refresh() {
        scope.launch {
            status = "Loading..."
            try {
                val api = FridgemateApi(serverUrl)
                val next = withContext(Dispatchers.IO) {
                    Triple(api.alerts(), api.inventory(), api.recipes()) to api.caregiverSummary()
                }
                alerts = next.first.first
                inventory = next.first.second
                recipes = next.first.third
                summary = next.second
                OfflineCache(context).saveSummary(next.second)
                next.first.first.firstOrNull()?.let { NotificationHelper(context).notifyAlert(it) }
                status = "Connected"
            } catch (error: Exception) {
                OfflineCache(context).loadSummary()?.let { summary = it }
                status = error.message ?: "Unable to connect"
            }
        }
    }

    val pantryPicker = rememberLauncherForActivityResult(
        ActivityResultContracts.PickMultipleVisualMedia(maxItems = 8)
    ) { uris ->
        scope.launch {
            status = "Uploading pantry photos..."
            status = try {
                val uploaded = withContext(Dispatchers.IO) {
                    FridgemateApi(serverUrl).uploadPantryPhotos(
                        contentResolver = context.contentResolver,
                        uris = uris
                    )
                }
                refresh()
                "Uploaded $uploaded pantry photo${if (uploaded == 1) "" else "s"}"
            } catch (error: Exception) {
                error.message ?: "Pantry upload failed"
            }
        }
    }

    Column(
        modifier = Modifier
            .fillMaxSize()
            .verticalScroll(rememberScrollState())
            .padding(20.dp),
        verticalArrangement = Arrangement.spacedBy(16.dp)
    ) {
        Text("Fridgemate", style = MaterialTheme.typography.headlineLarge)
        Text("Connect to your local Fridgemate server for alerts, pantry photos, and inventory review.")

        OutlinedTextField(
            value = serverUrl,
            onValueChange = { serverUrl = it },
            label = { Text("Server URL") },
            modifier = Modifier.fillMaxWidth()
        )

        Row(horizontalArrangement = Arrangement.spacedBy(10.dp)) {
            Button(onClick = {
                scope.launch {
                    status = "Pairing..."
                    status = try {
                        val ok = withContext(Dispatchers.IO) { FridgemateApi(serverUrl).health() }
                        if (ok) "Connected" else "Server did not report healthy"
                    } catch (error: Exception) {
                        error.message ?: "Unable to pair"
                    }
                }
            }) {
                Text("Pair")
            }
            Button(onClick = { refresh() }) {
                Text("Refresh")
            }
        }

        Button(onClick = {
            pantryPicker.launch(PickVisualMediaRequest(ActivityResultContracts.PickVisualMedia.ImageOnly))
        }) {
            Text("Upload Pantry Photos")
        }

        Text(status)

        CompanionCard("Caregiver", "Inventory ${summary.inventoryCount} · use soon ${summary.useSoonCount} · review ${summary.needsReviewCount}")
        CompanionCard("Pantry Photos", "Use the Android photo picker to upload weekly pantry images to /pantry/photos.")

        alerts.take(5).forEach { alert ->
            CompanionCard(alert.title, alert.message)
        }

        inventory.take(12).forEach { item ->
            Card(modifier = Modifier.fillMaxWidth()) {
                Column(modifier = Modifier.padding(16.dp), verticalArrangement = Arrangement.spacedBy(8.dp)) {
                    Text(item.name, style = MaterialTheme.typography.titleMedium)
                    Text("${item.location} · ${item.status} · ${if (item.confirmed) "confirmed" else "needs review"}")
                    if (!item.confirmed) {
                        Button(onClick = {
                            scope.launch {
                                withContext(Dispatchers.IO) { FridgemateApi(serverUrl).confirmItem(item.id) }
                                refresh()
                            }
                        }) {
                            Text("Confirm")
                        }
                    }
                }
            }
        }

        recipes.take(5).forEach { recipe ->
            CompanionCard(recipe.name, "Match score ${recipe.score}%")
        }
    }
}

@Composable
fun CompanionCard(title: String, body: String) {
    Card(modifier = Modifier.fillMaxWidth()) {
        Column(modifier = Modifier.padding(16.dp), verticalArrangement = Arrangement.spacedBy(6.dp)) {
            Text(title, style = MaterialTheme.typography.titleMedium)
            Text(body)
        }
    }
}
