package ai.mordecai.shell.observation

import android.graphics.Bitmap
import android.graphics.Canvas
import android.graphics.Color
import android.graphics.Paint
import android.graphics.Rect

/**
 * Compares two screenshots pixel-by-pixel to detect visual differences.
 *
 * Supports configurable thresholds, ignore regions, and optional diff image
 * generation. Accounts for dynamic content (clocks, animations) through
 * configurable thresholds.
 */
class VisualComparator {

    /**
     * Compare two bitmaps and return the comparison result.
     *
     * @param baseline The reference/baseline screenshot.
     * @param current The screenshot to compare against the baseline.
     * @param config Comparison configuration.
     * @return ComparisonResult with difference metrics.
     */
    fun compare(
        baseline: Bitmap,
        current: Bitmap,
        config: ComparisonConfig = ComparisonConfig(),
    ): ComparisonResult {
        // If dimensions differ, we can't do pixel comparison
        if (baseline.width != current.width || baseline.height != current.height) {
            return ComparisonResult(
                areIdentical = false,
                differencePercentage = 100f,
                differentPixelCount = baseline.width * baseline.height,
                totalPixelCount = baseline.width * baseline.height,
                averageDifference = 255f,
                changeDescription = "Dimensions differ: ${baseline.width}x${baseline.height} vs ${current.width}x${current.height}",
            )
        }

        val totalPixels = baseline.width * baseline.height
        val baselinePixels = IntArray(baseline.width * baseline.height)
        val currentPixels = IntArray(current.width * current.height)

        baseline.getPixels(baselinePixels, 0, baseline.width, 0, 0, baseline.width, baseline.height)
        current.getPixels(currentPixels, 0, current.width, 0, 0, current.width, current.height)

        var differentCount = 0
        var totalDifference = 0
        val diffBitmap = if (config.generateDiffImage) {
            Bitmap.createBitmap(baseline.width, baseline.height, Bitmap.Config.ARGB_8888)
        } else null

        if (config.generateDiffImage && diffBitmap != null) {
            val diffPixels = IntArray(totalPixels)
            for (i in baselinePixels.indices) {
                if (ignoreRegion(i % baseline.width, i / baseline.width, config)) {
                    diffPixels[i] = currentPixels[i]
                    continue
                }

                val diff = pixelDifference(baselinePixels[i], currentPixels[i])
                totalDifference += diff

                if (diff > config.pixelDifferenceThreshold) {
                    differentCount++
                    if (diffBitmap != null) {
                        diffPixels[i] = 0xFFFF0000.toInt() // Red for differences
                    } else {
                        diffPixels[i] = currentPixels[i]
                    }
                } else {
                    if (diffBitmap != null) {
                        diffPixels[i] = 0xFFFFFFFF.toInt() // White for similar pixels
                    } else {
                        diffPixels[i] = currentPixels[i]
                    }
                }
            }
            diffBitmap.setPixels(diffPixels, 0, baseline.width, 0, 0, baseline.width, baseline.height)
        } else {
            for (i in baselinePixels.indices) {
                if (ignoreRegion(i % baseline.width, i / baseline.width, config)) {
                    continue
                }
                val diff = pixelDifference(baselinePixels[i], currentPixels[i])
                totalDifference += diff
                if (diff > config.pixelDifferenceThreshold) {
                    differentCount++
                }
            }
        }

        val differencePercentage = if (totalPixels > 0) {
            (differentCount.toFloat() / totalPixels) * 100f
        } else 0f

        val averageDifference = if (totalPixels > 0) {
            totalDifference.toFloat() / totalPixels
        } else 0f

        val areIdentical = differencePercentage <= config.maxDifferencePercentage &&
            differentCount <= config.maxDifferentPixels

        val changeDescription = if (areIdentical) {
            "Identical within thresholds"
        } else {
            "${differentCount} pixels differ (${String.format("%.2f", differencePercentage)}% of ${totalPixels})"
        }

        return ComparisonResult(
            areIdentical = areIdentical,
            differencePercentage = differencePercentage,
            differentPixelCount = differentCount,
            totalPixelCount = totalPixels,
            averageDifference = averageDifference,
            diffImage = diffBitmap,
            changeDescription = changeDescription,
        )
    }

    /**
     * Check if a pixel at (x, y) is in an ignore region.
     */
    private fun ignoreRegion(x: Int, y: Int, config: ComparisonConfig): Boolean {
        return config.ignoreRegions.any { rect ->
            x >= rect.left && x < rect.right && y >= rect.top && y < rect.bottom
        }
    }

    /**
     * Compute pixel difference between two ARGB colors.
     *
     * Returns a value 0-255 representing the average absolute difference
     * across all four channels.
     */
    private fun pixelDifference(pixel1: Int, pixel2: Int): Int {
        val r1 = (pixel1 shr 16) and 0xFF
        val g1 = (pixel1 shr 8) and 0xFF
        val b1 = pixel1 and 0xFF
        val a1 = (pixel1 shr 24) and 0xFF

        val r2 = (pixel2 shr 16) and 0xFF
        val g2 = (pixel2 shr 8) and 0xFF
        val b2 = pixel2 and 0xFF
        val a2 = (pixel2 shr 24) and 0xFF

        val diff = (abs(r1 - r2) + abs(g1 - g2) + abs(b1 - b2) + abs(a1 - a2)) / 4
        return diff
    }

    private fun abs(x: Int): Int = if (x < 0) -x else x

    /**
     * Check if two bitmaps are identical within default thresholds.
     */
    fun areIdentical(baseline: Bitmap, current: Bitmap): Boolean {
        return compare(baseline, current).areIdentical
    }

    /**
     * Create a diff image with highlighted differences.
     */
    fun createDiffImage(baseline: Bitmap, current: Bitmap): Bitmap? {
        val config = ComparisonConfig(generateDiffImage = true)
        return compare(baseline, current, config).diffImage
    }

    /**
     * Generate an annotated comparison report as text.
     */
    fun generateReport(baseline: Bitmap, current: Bitmap, config: ComparisonConfig = ComparisonConfig()): String {
        val result = compare(baseline, current, config)
        return buildString {
            appendLine("Visual Comparison Report")
            appendLine("========================")
            appendLine("Baseline: ${baseline.width}x${baseline.height}")
            appendLine("Current: ${current.width}x${current.height}")
            appendLine("Identical: ${result.areIdentical}")
            appendLine("Different pixels: ${result.differentPixelCount} / ${result.totalPixelCount}")
            appendLine("Difference: ${String.format("%.2f", result.differencePercentage)}%")
            appendLine("Average pixel difference: ${String.format("%.2f", result.averageDifference)}")
            appendLine("Threshold: pixel diff > ${config.pixelDifferenceThreshold}")
            appendLine("Max different pixels: ${config.maxDifferentPixels}")
            appendLine("Max percentage: ${config.maxDifferencePercentage}%")
            appendLine("Change: ${result.changeDescription}")
        }
    }

    companion object {
        /**
         * Default comparison configuration.
         */
        val defaultConfig = ComparisonConfig()
    }
}
