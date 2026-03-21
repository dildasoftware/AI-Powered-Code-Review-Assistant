
import asyncio
import sys
import os
import uuid
import dataclasses
from typing import Any

# Add backend to path
sys.path.insert(0, os.getcwd())

async def debug_pipeline():
    print("--- STARTING DEEP DIAGNOSTIC ---")
    try:
        from app.core.orchestrator import ReviewOrchestrator
        from app.domain.entities import ReviewContext, StudentLevel
        
        orch = ReviewOrchestrator()
        ctx = ReviewContext(
            submission_id=uuid.uuid4(),
            code="print('Hello World')",
            language="python",
            student_level=StudentLevel.BEGINNER,
            assignment_goal="Testing diagnostic script",
            assignment_constraints=[],
            attempt_number=1
        )
        
        print("Running Orchestrator...")
        report = await orch.run(ctx)
        print("Orchestrator finished successfully!")
        
        print(f"Report ID: {report.submission_id}")
        print(f"Bugs found: {len(report.bugs)}")
        
        # Test serialization (The most common 500 point)
        print("Testing manual serialization...")
        for bug in report.bugs:
            try:
                # Check if it's an enum or string
                sev = bug.severity.value if hasattr(bug.severity, 'value') else bug.severity
                conf = bug.confidence_tier.value if hasattr(bug.confidence_tier, 'value') else bug.confidence_tier
                print(f"Bug {bug.id}: severity={sev}, confidence={conf}")
            except Exception as e:
                print(f"!!! CRASH in BUG serialization: {e}")
                
        print("--- DIAGNOSTIC COMPLETE ---")
        
    except Exception as e:
        print(f"!!! CRITICAL FAILURE: {e}")
        import traceback
        traceback.print_exc()

if __name__ == "__main__":
    asyncio.run(debug_pipeline())
