"""Mordecai Unlock Intelligence subsystem.

Legitimate device-unlock research: device identification, firmware
identification, OEM unlock policy research, bootloader capability
assessment, Verified Boot analysis, public firmware and device-tree
research, publicly documented vulnerability research, evidence
collection, source provenance, cross-verification, contradiction
detection, risk assessment, and feasibility reporting.

SAFETY BOUNDARIES (non-negotiable):
- This subsystem NEVER executes exploits, bypasses secure boot,
  writes boot partitions, erases user data, flashes firmware, or
  unlocks a bootloader.
- It may only analyze public technical documentation, firmware
  metadata, source code, and documented device behavior.
- Official, user-authorized unlock workflows may be documented and
  prepared with exact device-specific checks and warnings.
- Destructive device operations remain separate, explicit,
  operator-confirmed actions with a verified recovery path.
- It never claims a device has an unlock route merely because a
  theoretical vulnerability is imaginable.
- SIM unlocking is never conflated with bootloader unlocking.
- OEM unlocking availability in Android settings is never treated
  as proof that a particular device can successfully unlock.
- Root detection never proves bootloader state.
"""

from mordecai.unlock_intel.models import (
    DeviceField,
    DeviceProfile,
    EvidenceClassification,
    FeasibilityClassification,
    ResearchRecord,
    UnlockFeasibilityReport,
    RootAccessInventory,
    RootAccessOption,
)
from mordecai.unlock_intel.device_profile import collect_device_profile, DeviceProfiler
from mordecai.unlock_intel.research import (
    UnlockResearcher,
    assess_device,
    inventory_root_access_options,
)
from mordecai.unlock_intel.root_engine import (
    DiscoveryModuleResult,
    DiscoveryStatus,
    FailureClassification,
    RootAssessmentReport,
    RootConsentManager,
    RootDiscoveryEngine,
    RootOperationCoordinator,
    RootOperationResult,
    RootAuditLogger,
    RootRecoveryEngine,
)
from mordecai.unlock_intel.root_operations import (
    AdbDeviceService,
    ArtifactVerificationError,
    BootloaderUnlockService,
    DeviceAuthorizationService,
    DeviceOperationJournal,
    DeviceOperationPreflight,
    DeviceOperationRegistry,
    DeviceStateVerifier,
    FakeFastbootAdapter,
    FastbootDeviceService,
    FastbootExecutionResult,
    FirmwareAcquisitionService,
    FirmwareArtifactVerifier,
    OperationAuthorization,
    OperationExecutionState,
    PartitionOperationService,
    PreflightResult,
    ProcedureRecord,
    RealPlatformToolsAdapter,
    RootOperationContract,
    default_device_operation_registry,
)
from mordecai.unlock_intel.vulnerability import (
    AdvisoryApplicability,
    AdvisoryRecord,
    AssessedAdvisory,
    PublicAdvisoryLookup,
    VulnerabilityIntelligenceEngine,
    VulnerabilityReport,
    EvidenceConfidence,
)
from mordecai.unlock_intel.samsung_firmware import (
    PrivilegedSurfaceReference,
    SamsungFirmwareReference,
    firmware_reference_for,
    privileged_surface_reference_for,
    parse_samsung_fingerprint,
)
from mordecai.unlock_intel.dipe import DeviceIntelligenceEngine, DipeReport

__all__ = [
    "DeviceField",
    "DeviceProfile",
    "EvidenceClassification",
    "FeasibilityClassification",
    "ResearchRecord",
    "UnlockFeasibilityReport",
    "RootAccessInventory",
    "RootAccessOption",
    "inventory_root_access_options",
    "DiscoveryModuleResult",
    "DiscoveryStatus",
    "FailureClassification",
    "RootAssessmentReport",
    "RootConsentManager",
    "RootDiscoveryEngine",
    "RootOperationCoordinator",
    "RootOperationResult",
    "RootAuditLogger",
    "RootRecoveryEngine",
    "AdbDeviceService",
    "ArtifactVerificationError",
    "BootloaderUnlockService",
    "DeviceAuthorizationService",
    "DeviceOperationJournal",
    "DeviceOperationPreflight",
    "DeviceOperationRegistry",
    "DeviceStateVerifier",
    "FakeFastbootAdapter",
    "FastbootDeviceService",
    "FastbootExecutionResult",
    "FirmwareAcquisitionService",
    "FirmwareArtifactVerifier",
    "OperationAuthorization",
    "OperationExecutionState",
    "PartitionOperationService",
    "PreflightResult",
    "ProcedureRecord",
    "RealPlatformToolsAdapter",
    "RootOperationContract",
    "default_device_operation_registry",
    "AdvisoryApplicability",
    "AdvisoryRecord",
    "AssessedAdvisory",
    "PublicAdvisoryLookup",
    "VulnerabilityIntelligenceEngine",
    "VulnerabilityReport",
    "EvidenceConfidence",
    "collect_device_profile",
    "DeviceProfiler",
    "UnlockResearcher",
    "assess_device",
    "PrivilegedSurfaceReference",
    "SamsungFirmwareReference",
    "firmware_reference_for",
    "privileged_surface_reference_for",
    "parse_samsung_fingerprint",
    "DeviceIntelligenceEngine",
    "DipeReport",
]
