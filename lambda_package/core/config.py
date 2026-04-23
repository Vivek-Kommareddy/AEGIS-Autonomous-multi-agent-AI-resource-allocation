"""
ARCHON Configuration — loaded from environment variables with sensible defaults.
"""

import os
from dataclasses import dataclass, field


@dataclass
class ARCHONConfig:
    # ── Simulation ─────────────────────────────────────────────────────────
    max_ticks: int = int(os.getenv("MAX_TICKS", "30"))
    tick_interval_seconds: float = float(os.getenv("TICK_INTERVAL", "6.0"))
    simulation_speed: float = float(os.getenv("SIMULATION_SPEED", "1.0"))

    # ── Resource Pool ──────────────────────────────────────────────────────
    total_cpu: int = int(os.getenv("TOTAL_CPU", "128"))
    total_gpu: int = int(os.getenv("TOTAL_GPU", "32"))
    total_memory_gb: int = int(os.getenv("TOTAL_MEMORY_GB", "1024"))
    total_network_mbps: int = int(os.getenv("TOTAL_NETWORK_MBPS", "10000"))

    # ── Economy ────────────────────────────────────────────────────────────
    budget_per_tick: float = float(os.getenv("BUDGET_PER_TICK", "500.0"))
    cpu_price_per_core: float = float(os.getenv("CPU_PRICE", "2.5"))
    gpu_price_per_unit: float = float(os.getenv("GPU_PRICE", "15.0"))
    memory_price_per_gb: float = float(os.getenv("MEMORY_PRICE", "0.5"))
    sla_penalty_per_violation: float = float(os.getenv("SLA_PENALTY", "50.0"))

    # ── Claude ──────────────────────────────────────────────────────────────
    use_real_claude: bool = os.getenv("USE_REAL_CLAUDE", "false").lower() == "true"
    anthropic_api_key: str = os.getenv("ANTHROPIC_API_KEY", "")
    claude_model: str = os.getenv("CLAUDE_MODEL", "claude-opus-4-6")

    # ── API ─────────────────────────────────────────────────────────────────
    api_host: str = os.getenv("API_HOST", "0.0.0.0")
    api_port: int = int(os.getenv("API_PORT", "8000"))

    # ── Database ────────────────────────────────────────────────────────────
    db_url: str = os.getenv("DB_URL", "sqlite+aiosqlite:///./archon.db")
    dynamodb_table: str = os.getenv("DYNAMODB_TABLE", "")

    @property
    def effective_tick_interval(self) -> float:
        return self.tick_interval_seconds / self.simulation_speed


# Global singleton
config = ARCHONConfig()
