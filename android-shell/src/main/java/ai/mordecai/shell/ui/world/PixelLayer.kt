package ai.mordecai.shell.ui.world

// ━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━
// Render layer ordering for a living world scene.
// Layers are drawn bottom-to-top. The interface layer sits above the world so
// controls remain readable and tappable; particles sit above the interface so
// effects appear on top of chrome without hiding input.
// ━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━

enum class PixelLayer(val drawOrder: Int) {
    Background(0),        // Distant atmospheric background
    Silhouette(1),        // Environmental silhouettes
    Midground(2),         // Buildings, trees, shelves, equipment
    Interface(3),         // Interactive controls and panels
    Foreground(4),        // Foreground decorations
    Particles(5);         // Contextual particles and visual effects

    companion object {
        val all = entries.sortedBy { it.drawOrder }
    }
}
