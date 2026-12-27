plugins {
    application
}

group = "ai.mordecai.mcp"
version = "1.0.0"

repositories {
    mavenCentral()
}

dependencies {
    implementation("io.github.terseprompts.fastmcp:fastmcp-java:0.5.0-beta")
    testImplementation("org.junit.jupiter:junit-jupiter:5.10.0")
    testImplementation("org.assertj:assertj-core:3.25.3")
}

application {
    mainClass = "ai.mordecai.mcp.MordecaiMcpServer"
}

tasks.withType<JavaCompile>().configureEach {
    // Java 17 bytecode without Gradle toolchain auto-provisioning.
    // The Gradle launcher and JAVA_HOME must be a JDK 17+.
    options.release = 17
    // Required by FastMCP4J to resolve @McpTool parameter names.
    options.compilerArgs.add("-parameters")
}

tasks.withType<Test> {
    useJUnitPlatform()
    systemProperty("java.io.tmpdir", if (System.getenv("HARNESS_SCRATCH") == null) "/tmp" else System.getenv("HARNESS_SCRATCH") + "/tmp")
}
