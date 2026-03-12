import { Audio } from "expo-av";
import * as Speech from "expo-speech";
import * as FileSystem from "expo-file-system";
import { GROQ_API_KEY, GROQ_BASE_URL } from "../constants/config";

// --- Audio Recording State ---
let recording: Audio.Recording | null = null;

// --- Text to Speech (using expo-speech) ---

export const speak = (text: string, onDone?: () => void) => {
  Speech.speak(text, {
    language: "en-US",
    rate: 1.0,
    onDone: onDone,
  });
};

export const stopSpeaking = () => {
  Speech.stop();
};

export const isSpeaking = async (): Promise<boolean> => {
  return await Speech.isSpeakingAsync();
};

// --- Speech to Text (using expo-av + Groq Whisper) ---

export const initVoice = async (): Promise<boolean> => {
  try {
    // Request audio recording permissions
    const { status } = await Audio.requestPermissionsAsync();
    if (status !== "granted") {
      console.error("Audio recording permission not granted");
      return false;
    }

    // Set audio mode for recording and routing to EARPIECE
    await Audio.setAudioModeAsync({
      allowsRecordingIOS: true,
      playsInSilentModeIOS: true,
      staysActiveInBackground: true,
      // Route to earpiece on Android
      playThroughEarpieceAndroid: true,
      shouldDuckAndroid: true,
    });

    return true;
  } catch (error) {
    console.error("Failed to initialize voice:", error);
    return false;
  }
};

export const startListening = async (): Promise<boolean> => {
  try {
    // Stop any existing recording
    if (recording) {
      await cancelListening();
    }

    // Stop TTS if speaking
    stopSpeaking();

    // Create and start new recording
    const { recording: newRecording } = await Audio.Recording.createAsync(
      Audio.RecordingOptionsPresets.HIGH_QUALITY,
    );

    recording = newRecording;
    console.log("Recording started");
    return true;
  } catch (error) {
    console.error("Failed to start recording:", error);
    return false;
  }
};

export const stopListening = async (): Promise<string | null> => {
  if (!recording) {
    console.log("No active recording to stop");
    return null;
  }

  try {
    console.log("Stopping recording...");
    await recording.stopAndUnloadAsync();

    // Reset audio mode
    await Audio.setAudioModeAsync({
      allowsRecordingIOS: false,
    });

    const uri = recording.getURI();
    recording = null;

    if (!uri) {
      console.error("No recording URI available");
      return null;
    }

    console.log("Recording saved to:", uri);

    return uri;
  } catch (error) {
    console.error("Failed to stop recording:", error);
    recording = null;
    return null;
  }
};

export const cancelListening = async (): Promise<void> => {
  if (!recording) return;

  try {
    await recording.stopAndUnloadAsync();
    const uri = recording.getURI();
    recording = null;

    // Clean up without transcribing
    if (uri) {
      try {
        await FileSystem.deleteAsync(uri);
      } catch (e) {
        // Ignore cleanup errors
      }
    }
  } catch (error) {
    console.error("Failed to cancel recording:", error);
    recording = null;
  }
};

export const isRecording = (): boolean => {
  return recording !== null;
};

// --- Cleanup ---

export const destroyVoice = async (): Promise<void> => {
  await cancelListening();
  stopSpeaking();
};
