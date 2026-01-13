import sys
import os
import argparse
from datetime import datetime

# Add parent directory to path
sys.path.insert(0, os.path.abspath(os.path.join(os.path.dirname(__file__), '..')))

from detection.ring_detector import RingDetector
from utils.logger import setup_logger

logger = setup_logger(__name__)

def main():
    parser = argparse.ArgumentParser(description='Run Fraud Ring Detection Algorithms')
    parser.add_argument('--threshold', type=float, default=0.6, help='Minimum confidence score (0.0-1.0)')
    args = parser.parse_args()
    
    print("\n=== AUTO INSURANCE FRAUD DETECTION SYSTEM ===")
    print(f"Started: {datetime.now().strftime('%Y-%m-%d %H:%M:%S')}")
    print(f"Confidence Threshold: {args.threshold}")
    
    try:
        # Initialize detector
        print("\n1. Initializing Detection Engine...")
        detector = RingDetector()
        
        # Override threshold if provided
        if args.threshold:
            detector.thresholds['min_confidence'] = args.threshold
            
        # Run detection
        print("2. Running Detection Algorithms...")
        print("   • Shared Entity Analysis")
        print("   • Accident Pattern Recognition")
        print("   • Witness Network Analysis")
        print("   • Vehicle Sharing (Cloning) Check")
        
        detected_rings = detector.detect_fraud_rings()
        
        if not detected_rings:
            print("\nNo fraud rings detected above the confidence threshold.")
            return
            
        print(f"\n   [OK] Detected {len(detected_rings)} potential fraud rings.")
        
        # Save to database
        print(f"\n3. Saving Results to Database...")
        count = detector.create_fraud_ring_nodes(detected_rings)
        
        print(f"\n   [OK] Successfully labeled {count} fraud communities in the database.")
        print("\n=== DETECTION COMPLETE ===")
        
    except Exception as e:
        logger.error(f"Detection failed: {e}", exc_info=True)
        print(f"\n[ERROR] Error: {str(e)}")
        sys.exit(1)

if __name__ == "__main__":
    main()
