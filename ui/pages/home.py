"""
Home page - Upload and detect cracks
"""

import streamlit as st
import numpy as np
import sys
from pathlib import Path
import tempfile

sys.path.append(str(Path(__file__).parent.parent.parent))

from src.preprocessing.audio_loader import AudioLoader
from src.detection.detector import RailDetector
from src.utils.visualization import plot_waveform, plot_spectrogram, plot_mfcc
from config.settings import *
from ui import theme
import matplotlib.pyplot as plt


def render():
    theme.page_header("Detect", "Upload a recording made inside a train and get its ripple score.", "listen")
    
    # File upload
    uploaded_file = st.file_uploader(
        "Upload Railway Audio Recording",
        type=['wav', 'mp3', 'flac', 'ogg'],
        help="Upload trackside or onboard acoustic recording (WAV, MP3, FLAC, OGG)"
    )
    
    if uploaded_file is not None:
        # Initialize detector
        detector = RailDetector()
        
        # Load audio
        with st.spinner("Loading audio file..."):
            audio_loader = AudioLoader(sample_rate=SAMPLE_RATE, duration=None)
            
            # Decoded from a temporary file that is always removed
            with tempfile.TemporaryDirectory() as folder:
                temp_path = Path(folder) / f"upload{Path(uploaded_file.name).suffix.lower()}"
                temp_path.write_bytes(uploaded_file.getbuffer())
                try:
                    audio, sr = audio_loader.load(str(temp_path))
                except Exception:
                    audio, sr = np.zeros(0), SAMPLE_RATE
            if len(audio) < sr or not audio_loader.validate_audio(audio, sr):
                theme.message("Tapper couldn't hear that", "The file is unreadable, silent or shorter than a second.", "puzzled", "note")
                return
            duration = len(audio) / sr
        
        with st.spinner("Listening..."):
            result = detector.analyze(audio, sr)
            audio_clean = result['filtered']
        
        # The score first, then what is behind it
        real = result['model'] == 'corrugation'
        if result['verdict'] == 'unsure':
            theme.message("No verdict", result['recommendation'], "puzzled", "note")
        else:
            title = (f"Likely {result['defect_type'].lower()}" if result['is_crack']
                     else "No strong ripple" if real else "No defect found")
            theme.score(result['defect_score'], "Ripple score" if real else "Defect score", title,
                        result['recommendation'], "alarm" if result['is_crack'] else "happy")
            st.caption("From 50% it is reported." + (
                f" This model hears ripples only, and in testing it flagged {detector.report['test']['false_alarms']:.0%} "
                "of smoother stretches by mistake." if real else ""))
            
            col1, col2 = st.columns(2)
            with col1:
                st.markdown("#### What it sounds most like")
                for name, share in sorted(result['class_scores'].items(), key=lambda x: -x[1]):
                    st.progress(share, text=f"{name}: {share:.0%}")
            with col2:
                st.markdown("#### Where in the recording")
                for part in result['timeline'][:12]:
                    st.progress(part['score'], text=f"{part['start']:.1f} to {part['end']:.1f} s: {part['score']:.0%}")
        
        # The recording itself
        st.markdown("---")
        st.subheader("Recording")
        st.audio(uploaded_file)
        col1, col2, col3, col4 = st.columns(4)
        col1.metric("Sample Rate", f"{sr} Hz")
        col2.metric("Duration", f"{duration:.2f}s")
        col3.metric("Samples", f"{len(audio):,}")
        col4.metric("RMS Level", f"{np.sqrt(np.mean(audio**2)):.3f}")
        
        # Feature values
        with st.expander("Technical Feature Values"):
            st.markdown("##### Extracted Acoustic Features")
            
            feature_col1, feature_col2, feature_col3 = st.columns(3)
            
            with feature_col1:
                st.metric("Spectral Centroid", f"{result['features']['spectral_centroid_mean']:.0f} Hz")
                st.metric("Zero Crossing Rate", f"{result['features']['zero_crossing_rate_mean']:.3f}")
                st.metric("RMS Energy", f"{result['features']['rms_energy_mean']:.3f}")
            
            with feature_col2:
                st.metric("Spectral Rolloff", f"{result['features']['spectral_rolloff_mean']:.0f} Hz")
                st.metric("Spectral Bandwidth", f"{result['features']['spectral_bandwidth_mean']:.0f} Hz")
                st.metric("High-Freq Energy", f"{result['features']['high_freq_energy']:.4f}")
            
            with feature_col3:
                st.metric("Onset Irregularity", f"{result['features']['onset_strength_std']:.3f}")
                st.metric("Impacts per Second", f"{result['features']['num_peaks']:.1f}")
                st.metric("Energy Variance", f"{result['features']['rms_energy_std']:.3f}")
        
        # Visualizations
        st.markdown("---")
        st.subheader("Signal Visualizations")
        
        tab1, tab2, tab3 = st.tabs(["Waveform", "Spectrogram", "MFCC"])
        
        with tab1:
            st.markdown("**Time-domain representation of the audio signal**")
            fig = plot_waveform(audio_clean, sr, title=f"Waveform - {uploaded_file.name}")
            st.pyplot(fig)
            plt.close()
        
        with tab2:
            st.markdown("**Frequency-time analysis showing spectral content**")
            fig = plot_spectrogram(audio_clean, sr, title=f"Spectrogram - {uploaded_file.name}")
            st.pyplot(fig)
            plt.close()
        
        with tab3:
            st.markdown("**Mel-Frequency Cepstral Coefficients for pattern recognition**")
            fig = plot_mfcc(audio_clean, sr, n_mfcc=N_MFCC, title=f"MFCC - {uploaded_file.name}")
            st.pyplot(fig)
            plt.close()
        
        # Export report
        st.markdown("---")
        col1, col2, col3 = st.columns([1, 1, 2])
        
        with col1:
            if st.button("Export Report", type="secondary"):
                st.info("Report export feature - Coming soon!")
        
        with col2:
            if st.button("Analyze Another", type="secondary"):
                st.rerun()
    
    else:
        # Welcome screen
        theme.message("Nothing to listen to yet", "Upload a recording above and the analysis appears here.", "sleep")
        st.markdown("""
        **System Capabilities:**
        - **Ripple detection:** Trained on real track, recorded inside a train
        - **Your own defects:** Train on labelled recordings in the Training page
        - **Real-time:** Get results in seconds
        - **Detailed Analysis:** Comprehensive acoustic feature extraction
        - **Visualizations:** Waveform, spectrogram, and MFCC analysis
        """)
        
        # Sample files
        st.markdown("---")
        st.markdown("### Try with Sample Files")
        st.info("""
        **Sample audio files available in `assets/` folder:**
        - `samples/track_rippled.ogg` and `track_smoother.ogg` - Real track, recorded inside a train. This model learned from them, so the website judges them with a copy that didn't
        - `train_sound.mp3` - Not from inside a train, so it gets no verdict
        
        Upload any of these files to see the system in action!
        """)
        
        # Expected format
        with st.expander("Supported Audio Formats"):
            st.markdown("""
            **Accepted Formats:**
            - WAV (Recommended)
            - MP3
            - FLAC
            - OGG
            
            **Optimal Specifications:**
            - Sample Rate: 22050 Hz or higher
            - Duration: 3-10 seconds
            - Channels: Mono (stereo will be converted)
            - Quality: Lossless or high bitrate
            
            **Defect Types Detected:**
            - Rippled rail (corrugation), with the bundled model
            - Cracks, weld failures and others only after you train on your own recordings
            """)
        
        # How it works
        with st.expander("How It Works"):
            st.markdown("""
            **Detection Process:**
            
            1. **Audio Preprocessing**
               - Bandpass filtering (300-8000 Hz)
               - Signal normalization
            
            2. **Feature Extraction**
               - Spectral analysis (centroid, bandwidth, rolloff)
               - Temporal features (zero-crossing rate, energy)
               - High-frequency transient detection
               - Pattern irregularity analysis
            
            3. **AI Classification**
               - Random Forest, XGBoost and SVM vote on each three seconds
               - Unfamiliar recordings get no verdict
               - Confidence scoring
               - Defect type identification
            
            4. **Results & Recommendations**
               - Detection status
               - Where in the recording it was heard
               - Maintenance recommendations
               - Detailed technical report
            """)

