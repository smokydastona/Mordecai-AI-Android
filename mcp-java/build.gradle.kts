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

java {
    toolchain {
        languageVersion = JavaLanguageVersion.of(17)
    }
}

tasks.withType<Test> {
    useJUnitPlatform()
}
