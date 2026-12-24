package ai.mordecai.shell.ui.world.particles

// ━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━
// Particle pool.
// Pre-allocates particles and recycles them so the render loop performs no
// per-frame allocations. Callers check out an inactive particle, initialize it,
// and check it back in when it expires.
// ━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━

class ParticlePool(private val capacity: Int) {
    private val particles = Array(capacity) { Particle(ParticlePreset("unused", androidx.compose.ui.graphics.Color.Transparent, 0f, 0f)) }

    fun size(): Int = capacity

    fun activeCount(): Int = particles.count { it.active }

    fun allActive(): List<Particle> = particles.filter { it.active }

    fun checkout(preset: ParticlePreset): Particle? {
        for (p in particles) {
            if (!p.active) {
                p.active = true
                p.preset = preset
                p.age = 0f
                p.opacity = 0f
                p.scale = 1f
                p.frame = 0
                return p
            }
        }
        return null // pool exhausted
    }

    fun checkin(particle: Particle) {
        particle.reset()
    }
}
