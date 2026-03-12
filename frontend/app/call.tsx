import React, { useState, useEffect, useRef, useCallback } from "react";
import {
  StyleSheet,
  Text,
  View,
  TouchableOpacity,
  ActivityIndicator,
  Alert,
  Animated,
  Platform,
  ScrollView,
} from "react-native";
import { LightSensor } from "expo-sensors";
import { useRouter } from "expo-router";
import { Ionicons } from "@expo/vector-icons";
import {
  initVoice,
  destroyVoice,
  startListening,
  stopListening,
  speak,
  stopSpeaking,
  cancelListening,
} from "../services/voice";
import { sendMessage } from "../services/api";

// Strip markdown formatting for TTS
const stripMarkdown = (text: string): string => {
  return text
    .replace(/^#{1,6}\s+/gm, "")
    .replace(/\*\*(.+?)\*\*/g, "$1")
    .replace(/__(.+?)__/g, "$1")
    .replace(/\*(.+?)\*/g, "$1")
    .replace(/_(.+?)_/g, "$1")
    .replace(/~~(.+?)~~/g, "$1")
    .replace(/`(.+?)`/g, "$1")
    .replace(/```[\s\S]*?```/g, "")
    .replace(/\[([^\]]+)\]\([^)]+\)/g, "$1")
    .replace(/!\[([^\]]*)\]\([^)]+\)/g, "$1")
    .replace(/^>\s+/gm, "")
    .replace(/^[-*_]{3,}$/gm, "")
    .replace(/^[\s]*[-*+]\s+/gm, "")
    .replace(/^[\s]*\d+\.\s+/gm, "")
    .replace(/\n{3,}/g, "\n\n")
    .trim();
};

const formatDuration = (seconds: number): string => {
  const mins = Math.floor(seconds / 60);
  const secs = seconds % 60;
  return `${mins.toString().padStart(2, "0")}:${secs.toString().padStart(2, "0")}`;
};

export default function CallScreen() {
  const router = useRouter();
  const [status, setStatus] = useState<
    "idle" | "listening" | "processing" | "speaking"
  >("idle");
  const [transcript, setTranscript] = useState("");
  const [isInitialized, setIsInitialized] = useState(false);
  const [isNearEar, setIsNearEar] = useState(false);
  const [isMuted, setIsMuted] = useState(false);
  const [isSpeakerOn, setIsSpeakerOn] = useState(false);
  const [callDuration, setCallDuration] = useState(0);
  const [inCall, setInCall] = useState(false);

  const [sessionId, setSessionId] = useState<string | undefined>(undefined);

  // Animation for pulsing avatar ring
  const pulseAnim = useRef(new Animated.Value(1)).current;
  const callTimerRef = useRef<ReturnType<typeof setInterval> | null>(null);

  // Call duration timer
  useEffect(() => {
    if (inCall) {
      callTimerRef.current = setInterval(() => {
        setCallDuration((prev) => prev + 1);
      }, 1000);
    } else {
      if (callTimerRef.current) {
        clearInterval(callTimerRef.current);
        callTimerRef.current = null;
      }
      setCallDuration(0);
    }
    return () => {
      if (callTimerRef.current) clearInterval(callTimerRef.current);
    };
  }, [inCall]);

  // Listening pulse animation
  useEffect(() => {
    if (status === "listening") {
      Animated.loop(
        Animated.sequence([
          Animated.timing(pulseAnim, {
            toValue: 1.08,
            duration: 800,
            useNativeDriver: true,
          }),
          Animated.timing(pulseAnim, {
            toValue: 1,
            duration: 800,
            useNativeDriver: true,
          }),
        ]),
      ).start();
    } else {
      pulseAnim.setValue(1);
    }
  }, [status]);

  // Proximity / Light Sensor
  useEffect(() => {
    LightSensor.isAvailableAsync().then((available) => {
      if (available) {
        LightSensor.setUpdateInterval(100);
        const subscription = LightSensor.addListener((data) => {
          setIsNearEar(data.illuminance < 10);
        });
        return () => {
          subscription.remove();
        };
      }
    });
  }, []);

  // Initialize Voice
  useEffect(() => {
    const init = async () => {
      const success = await initVoice();
      setIsInitialized(success);
      if (!success) {
        Alert.alert(
          "Permission Required",
          "Microphone permission is required for voice features. Please grant permission in settings.",
          [{ text: "OK", onPress: () => router.back() }],
        );
      }
    };
    init();
    return () => {
      destroyVoice();
    };
  }, []);

  // Start a new call
  const handleCall = useCallback(async () => {
    if (!isInitialized) {
      Alert.alert("Not Ready", "Voice is not initialized yet.");
      return;
    }
    setInCall(true);
    setTranscript("");
    setStatus("listening");
    const started = await startListening();
    if (!started) {
      console.error("Failed to start listening");
      setStatus("idle");
      setInCall(false);
      Alert.alert("Error", "Failed to start recording. Please try again.");
    }
  }, [isInitialized]);

  // Tap mic during call to stop & send, or start listening again
  const handleMicTap = useCallback(async () => {
    if (!inCall) return;

    if (status === "speaking") {
      // Interrupt AI speaking, start listening again
      stopSpeaking();
      setTranscript("");
      setStatus("listening");
      const started = await startListening();
      if (!started) {
        setStatus("idle");
      }
    } else if (status === "listening") {
      // Stop listening & send
      setStatus("processing");
      try {
        const uri = await stopListening();
        if (!uri) {
          setStatus("listening");
          setTranscript("");
          // Auto-restart listening
          await startListening();
          return;
        }

        await sendMessage(
          { audioUri: uri, sessionId },
          {
            onNodeStart: (node) => {
              setTranscript(`Processing: ${node}...`);
            },
            onSuccess: (data) => {
              if (data.thread_id && !sessionId) {
                setSessionId(data.thread_id);
              }
              const responseText =
                data.response?.summarized_response ||
                data.response?.final_response;
              if (responseText) {
                setStatus("speaking");
                setTranscript(responseText);
                const cleanText = stripMarkdown(responseText);
                speak(cleanText, async () => {
                  // After speaking, auto-start listening again
                  setTranscript("");
                  setStatus("listening");
                  await startListening();
                });
              } else {
                // No response, resume listening
                setStatus("listening");
                startListening();
              }
            },
            onError: (err) => {
              console.error(err);
              setStatus("listening");
              setTranscript("");
              startListening();
            },
          },
        );
      } catch (e) {
        console.error("Error processing voice:", e);
        setStatus("listening");
        startListening();
      }
    } else if (status === "idle") {
      // Resume listening
      setStatus("listening");
      await startListening();
    }
  }, [inCall, status, sessionId]);

  const handleEndCall = useCallback(async () => {
    stopSpeaking();
    await cancelListening();
    setInCall(false);
    setStatus("idle");
    setTranscript("");
    router.back();
  }, [router]);

  const getStatusLabel = () => {
    switch (status) {
      case "listening":
        return "Listening...";
      case "processing":
        return "Processing...";
      case "speaking":
        return "Speaking...";
      default:
        return "Connecting...";
    }
  };

  const getAvatarBorderColor = () => {
    switch (status) {
      case "listening":
        return "#4CAF50";
      case "processing":
        return "#FF9800";
      case "speaking":
        return "#2196F3";
      default:
        return "#555";
    }
  };

  return (
    <View style={styles.container}>
      {/* Top section: caller info */}
      <View style={styles.topSection}>
        <Text style={styles.callerName}>Life Buddy</Text>
        {inCall ? (
          <>
            <Text style={styles.callStatus}>{getStatusLabel()}</Text>
            <Text style={styles.callTimer}>{formatDuration(callDuration)}</Text>
          </>
        ) : (
          <Text style={styles.callStatus}>Voice Assistant</Text>
        )}
      </View>

      {/* Center section: avatar */}
      <View style={styles.centerSection}>
        <Animated.View
          style={[
            styles.avatarRing,
            {
              borderColor: getAvatarBorderColor(),
              transform: [{ scale: pulseAnim }],
            },
          ]}
        >
          <View style={styles.avatar}>
            <Ionicons
              name={
                status === "listening"
                  ? "mic"
                  : status === "speaking"
                    ? "volume-high"
                    : status === "processing"
                      ? "ellipsis-horizontal"
                      : "person"
              }
              size={52}
              color="#fff"
            />
          </View>
        </Animated.View>

        {/* Transcript / response area */}
        {inCall && transcript ? (
          <ScrollView
            style={styles.transcriptScroll}
            contentContainerStyle={styles.transcriptContent}
            showsVerticalScrollIndicator={false}
          >
            <Text style={styles.transcriptText}>{transcript}</Text>
          </ScrollView>
        ) : null}
      </View>

      {/* Bottom section: call controls */}
      <View style={styles.bottomSection}>
        {inCall ? (
          <>
            {/* Action buttons row */}
            <View style={styles.actionRow}>
              <TouchableOpacity
                style={styles.actionBtn}
                onPress={() => setIsMuted(!isMuted)}
                activeOpacity={0.7}
              >
                <View
                  style={[
                    styles.actionBtnCircle,
                    isMuted && styles.actionBtnActive,
                  ]}
                >
                  <Ionicons
                    name={isMuted ? "mic-off" : "mic"}
                    size={24}
                    color="#fff"
                  />
                </View>
                <Text style={styles.actionLabel}>
                  {isMuted ? "Unmute" : "Mute"}
                </Text>
              </TouchableOpacity>

              <TouchableOpacity
                style={styles.actionBtn}
                onPress={handleMicTap}
                disabled={status === "processing"}
                activeOpacity={0.7}
              >
                <View
                  style={[
                    styles.actionBtnCircle,
                    status === "listening" && styles.actionBtnListening,
                  ]}
                >
                  {status === "processing" ? (
                    <ActivityIndicator color="#fff" size="small" />
                  ) : (
                    <Ionicons
                      name={status === "listening" ? "send" : "mic"}
                      size={24}
                      color="#fff"
                    />
                  )}
                </View>
                <Text style={styles.actionLabel}>
                  {status === "listening"
                    ? "Send"
                    : status === "processing"
                      ? "Wait"
                      : "Speak"}
                </Text>
              </TouchableOpacity>

              <TouchableOpacity
                style={styles.actionBtn}
                onPress={() => setIsSpeakerOn(!isSpeakerOn)}
                activeOpacity={0.7}
              >
                <View
                  style={[
                    styles.actionBtnCircle,
                    isSpeakerOn && styles.actionBtnActive,
                  ]}
                >
                  <Ionicons
                    name={isSpeakerOn ? "volume-high" : "volume-medium"}
                    size={24}
                    color="#fff"
                  />
                </View>
                <Text style={styles.actionLabel}>Speaker</Text>
              </TouchableOpacity>
            </View>

            {/* End call button */}
            <TouchableOpacity
              style={styles.endCallBtn}
              onPress={handleEndCall}
              activeOpacity={0.8}
            >
              <Ionicons
                name="call"
                size={32}
                color="#fff"
                style={styles.rotatedIcon}
              />
            </TouchableOpacity>
          </>
        ) : (
          /* Idle: show green call button */
          <TouchableOpacity
            style={styles.callBtn}
            onPress={handleCall}
            activeOpacity={0.8}
          >
            <Ionicons name="call" size={36} color="#fff" />
          </TouchableOpacity>
        )}
      </View>

      {/* Screen Off Overlay when near ear */}
      {isNearEar && (
        <View style={styles.screenOffOverlay}>
          <View style={styles.screenOffContent}>
            <Ionicons name="ear" size={40} color="#374151" />
            <Text style={styles.screenOffText}>On Call</Text>
          </View>
        </View>
      )}
    </View>
  );
}

const styles = StyleSheet.create({
  container: {
    flex: 1,
    backgroundColor: "#121212",
    justifyContent: "space-between",
  },
  // --- Top Section ---
  topSection: {
    alignItems: "center",
    paddingTop: Platform.OS === "android" ? 60 : 80,
    paddingBottom: 12,
  },
  callerName: {
    color: "#fff",
    fontSize: 28,
    fontWeight: "700",
    letterSpacing: 0.3,
  },
  callStatus: {
    color: "#aaa",
    fontSize: 15,
    marginTop: 6,
    fontWeight: "400",
  },
  callTimer: {
    color: "#81C784",
    fontSize: 16,
    marginTop: 4,
    fontWeight: "600",
    fontVariant: ["tabular-nums"],
  },
  // --- Center Section ---
  centerSection: {
    flex: 1,
    alignItems: "center",
    justifyContent: "center",
    paddingHorizontal: 24,
  },
  avatarRing: {
    width: 140,
    height: 140,
    borderRadius: 70,
    borderWidth: 3,
    justifyContent: "center",
    alignItems: "center",
  },
  avatar: {
    width: 124,
    height: 124,
    borderRadius: 62,
    backgroundColor: "#2C2C2C",
    justifyContent: "center",
    alignItems: "center",
  },
  transcriptScroll: {
    marginTop: 28,
    maxHeight: 160,
    width: "100%",
  },
  transcriptContent: {
    paddingHorizontal: 8,
  },
  transcriptText: {
    color: "#ccc",
    fontSize: 15,
    textAlign: "center",
    lineHeight: 22,
  },
  // --- Bottom Section ---
  bottomSection: {
    alignItems: "center",
    paddingBottom: Platform.OS === "ios" ? 50 : 40,
    paddingTop: 16,
  },
  actionRow: {
    flexDirection: "row",
    justifyContent: "center",
    gap: 40,
    marginBottom: 36,
  },
  actionBtn: {
    alignItems: "center",
  },
  actionBtnCircle: {
    width: 56,
    height: 56,
    borderRadius: 28,
    backgroundColor: "#333",
    justifyContent: "center",
    alignItems: "center",
  },
  actionBtnActive: {
    backgroundColor: "#555",
  },
  actionBtnListening: {
    backgroundColor: "#4CAF50",
  },
  actionLabel: {
    color: "#aaa",
    fontSize: 12,
    marginTop: 6,
    fontWeight: "500",
  },
  // Green call button (idle)
  callBtn: {
    width: 72,
    height: 72,
    borderRadius: 36,
    backgroundColor: "#4CAF50",
    justifyContent: "center",
    alignItems: "center",
    elevation: 6,
    shadowColor: "#4CAF50",
    shadowOffset: { width: 0, height: 4 },
    shadowOpacity: 0.4,
    shadowRadius: 8,
  },
  // Red end call button
  endCallBtn: {
    width: 72,
    height: 72,
    borderRadius: 36,
    backgroundColor: "#F44336",
    justifyContent: "center",
    alignItems: "center",
    elevation: 6,
    shadowColor: "#F44336",
    shadowOffset: { width: 0, height: 4 },
    shadowOpacity: 0.4,
    shadowRadius: 8,
  },
  rotatedIcon: {
    transform: [{ rotate: "135deg" }],
  },
  // --- Screen Off Overlay ---
  screenOffOverlay: {
    ...StyleSheet.absoluteFillObject,
    backgroundColor: "#000",
    zIndex: 1000,
    justifyContent: "center",
    alignItems: "center",
  },
  screenOffContent: {
    alignItems: "center",
  },
  screenOffText: {
    color: "#374151",
    fontSize: 16,
    marginTop: 12,
    fontWeight: "500",
  },
});
