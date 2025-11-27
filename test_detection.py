#!/usr/bin/env python3
"""
Test script to verify crack detection with sample audio files
"""

import sys
from pathlib import Path
sys.path.append(str(Path(__file__).parent))

from src.preprocessing.audio_loader import AudioLoader
from src.models.smart_detector import SmartCrackDetector
import librosa

def test_audio_file(filepath, expected_status):
    """Test a single audio file"""
    print(f"\n{'='*60}")
    print(f"Testing: {filepath}")
    print(f"Expected: {expected_status}")
    print(f"{'='*60}")
    
    # Load audio
    try:
        audio, sr = librosa.load(filepath, sr=22050, duration=None)
        print(f"✓ Loaded: {len(audio)/sr:.2f}s @ {sr}Hz")
    except Exception as e:
        print(f"✗ Error loading: {e}")
        return False
    
    # Run detection
    detector = SmartCrackDetector()
    result = detector.analyze_audio(audio, sr, Path(filepath).name)
    
    # Display results
    print(f"\nRESULTS:")
    print(f"  Status: {result['status']}")
    print(f"  Is Crack: {result['is_crack']}")
    print(f"  Confidence: {result['confidence']:.1%}")
    
    if result['is_crack']:
        print(f"  Defect Type: {result['defect_type']}")
        print(f"  Severity: {result['severity']}")
    
    print(f"  Recommendation: {result['recommendation'][:80]}...")
    
    # Verify expected result
    if expected_status == "CRACK":
        success = result['is_crack']
    else:
        success = not result['is_crack']
    
    if success:
        print(f"\n✅ TEST PASSED - Correctly identified as {expected_status}")
    else:
        print(f"\n❌ TEST FAILED - Expected {expected_status}, got {'CRACK' if result['is_crack'] else 'HEALTHY'}")
    
    return success

def main():
    """Run all tests"""
    print("\n🚂 Railway Crack Detection - Audio File Tests")
    print("="*60)
    
    # Test files
    test_files = [
        ("assets/train_crack_audio.mp3", "CRACK"),
        ("assets/train_normal_audio.mp3", "HEALTHY"),
        ("assets/train_sound.mp3", "UNKNOWN"),
    ]
    
    results = []
    for filepath, expected in test_files:
        if Path(filepath).exists():
            results.append(test_audio_file(filepath, expected))
        else:
            print(f"\n⚠️  File not found: {filepath}")
            results.append(False)
    
    # Summary
    print(f"\n\n{'='*60}")
    print(f"TEST SUMMARY")
    print(f"{'='*60}")
    print(f"Total: {len(results)}")
    print(f"Passed: {sum(results)}")
    print(f"Failed: {len(results) - sum(results)}")
    
    if all(results):
        print(f"\n✅ ALL TESTS PASSED!")
    else:
        print(f"\n⚠️  SOME TESTS FAILED")
    
    print(f"\n{'='*60}")
    print(f"You can now run: streamlit run app.py")
    print(f"{'='*60}\n")

if __name__ == "__main__":
    main()
