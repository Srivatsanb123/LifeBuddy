import React, { useState, useRef, useEffect } from "react";
import {
  StyleSheet,
  Text,
  View,
  TextInput,
  TouchableOpacity,
  FlatList,
  Platform,
  SafeAreaView,
  ActivityIndicator,
  Image,
  ScrollView,
  Alert,
  Animated,
  Keyboard,
} from "react-native";
import { useRouter } from "expo-router";
import { LinearGradient } from "expo-linear-gradient";
import Markdown from "react-native-markdown-display";
import { sendMessage } from "../services/api";
import * as ImagePicker from "expo-image-picker";
import { Ionicons } from "@expo/vector-icons";
import { Colors } from "../constants/theme";

type Message = {
  id: string;
  text: string;
  sender: "user" | "bot";
  thinking?: string; // Current thinking step
  images?: string[]; // User uploaded images
};

export default function ChatScreen() {
  const [messages, setMessages] = useState<Message[]>([]);
  const [input, setInput] = useState("");
  const [loading, setLoading] = useState(false);
  const [sessionId, setSessionId] = useState<string | undefined>(undefined);
  const [selectedImages, setSelectedImages] = useState<string[]>([]);
  const flatListRef = useRef<FlatList>(null);
  const router = useRouter();
  const keyboardHeight = useRef(new Animated.Value(0)).current;

  useEffect(() => {
    const keyboardShowEvent =
      Platform.OS === "ios" ? "keyboardWillShow" : "keyboardDidShow";
    const keyboardHideEvent =
      Platform.OS === "ios" ? "keyboardWillHide" : "keyboardDidHide";

    const showSubscription = Keyboard.addListener(keyboardShowEvent, (e) => {
      Animated.timing(keyboardHeight, {
        toValue: e.endCoordinates.height,
        duration: Platform.OS === "ios" ? 250 : 0,
        useNativeDriver: false,
      }).start();
    });

    const hideSubscription = Keyboard.addListener(keyboardHideEvent, () => {
      Animated.timing(keyboardHeight, {
        toValue: 0,
        duration: Platform.OS === "ios" ? 250 : 0,
        useNativeDriver: false,
      }).start();
    });

    return () => {
      showSubscription.remove();
      hideSubscription.remove();
    };
  }, []);

  const pickImage = async () => {
    const permissionResult =
      await ImagePicker.requestMediaLibraryPermissionsAsync();

    if (permissionResult.granted === false) {
      Alert.alert(
        "Permission Required",
        "You've refused to allow this app to access your photos!",
      );
      return;
    }

    const result = await ImagePicker.launchImageLibraryAsync({
      mediaTypes: ["images"],
      allowsEditing: true,
      quality: 1,
    });

    if (!result.canceled && result.assets && result.assets.length > 0) {
      if (selectedImages.length >= 2) {
        Alert.alert("Limit Reached", "You can select up to 2 images.");
        return;
      }
      setSelectedImages([...selectedImages, result.assets[0].uri]);
    }
  };

  const removeImage = (index: number) => {
    setSelectedImages(selectedImages.filter((_, i) => i !== index));
  };

  const handleSend = async () => {
    if ((!input.trim() && selectedImages.length === 0) || loading) return;

    const userMsg: Message = {
      id: Date.now().toString(),
      text: input,
      sender: "user",
      images: selectedImages.length > 0 ? [...selectedImages] : undefined,
    };

    setMessages((prev) => [...prev, userMsg]);

    const currentImages = [...selectedImages];
    const currentInput = input;

    setInput("");
    setSelectedImages([]);
    setLoading(true);

    // Placeholder for bot response
    const botMsgId = (Date.now() + 1).toString();
    const botMsg: Message = {
      id: botMsgId,
      text: "",
      sender: "bot",
      thinking: "Waiting...",
    };
    setMessages((prev) => [...prev, botMsg]);

    try {
      await sendMessage(
        {
          query: currentInput,
          imageUris: currentImages,
          sessionId: sessionId,
        },
        {
          onNodeStart: (node) => {
            setMessages((prev) =>
              prev.map((m) =>
                m.id === botMsgId
                  ? { ...m, thinking: `Processing: ${node}...` }
                  : m,
              ),
            );
          },
          onNodeComplete: (node) => {
            // Optional: Update thinking status
          },
          onToken: (token) => {
            setMessages((prev) =>
              prev.map((m) =>
                m.id === botMsgId
                  ? { ...m, text: m.text + token, thinking: undefined }
                  : m,
              ),
            );
          },
          onSuccess: (data) => {
            if (data.thread_id) setSessionId(data.thread_id);
            const finalText = data.response?.final_response;
            setMessages((prev) =>
              prev.map((m) =>
                m.id === botMsgId
                  ? {
                      ...m,
                      text: finalText || m.text,
                      thinking: undefined,
                    }
                  : m,
              ),
            );
            setLoading(false);
          },
          onError: (error) => {
            console.error(error);
            setMessages((prev) =>
              prev.map((m) =>
                m.id === botMsgId
                  ? {
                      ...m,
                      text: m.text + "\n\n**Error:** Something went wrong.",
                      thinking: undefined,
                    }
                  : m,
              ),
            );
            setLoading(false);
          },
        },
      );
    } catch (error) {
      console.error(error);
      setLoading(false);
    }
  };

  useEffect(() => {
    setTimeout(() => flatListRef.current?.scrollToEnd({ animated: true }), 100);
  }, [messages]);

  const renderItem = ({ item }: { item: Message }) => (
    <View
      style={[
        styles.msgContainer,
        item.sender === "user" ? styles.userMsg : styles.botMsg,
      ]}
    >
      {item.thinking && item.sender === "bot" && !item.text ? (
        <View style={styles.thinkingContainer}>
          <View style={styles.thinkingDot} />
          <View style={[styles.thinkingDot, styles.thinkingDotDelay1]} />
          <View style={[styles.thinkingDot, styles.thinkingDotDelay2]} />
          <Text style={styles.thinkingText}>{item.thinking}</Text>
        </View>
      ) : null}

      {item.images && item.images.length > 0 && (
        <View style={styles.imageContainer}>
          {item.images.map((uri, idx) => (
            <Image key={idx} source={{ uri }} style={styles.messageImage} />
          ))}
        </View>
      )}

      {item.text ? (
        item.sender === "user" ? (
          <Text style={styles.userText}>{item.text}</Text>
        ) : (
          <Markdown style={markdownStyles}>{item.text}</Markdown>
        )
      ) : null}
    </View>
  );

  return (
    <SafeAreaView style={styles.container}>
      <LinearGradient
        colors={["#6366F1", "#8B5CF6"]}
        start={{ x: 0, y: 0 }}
        end={{ x: 1, y: 1 }}
        style={styles.headerGradient}
      >
        <View style={styles.header}>
          <View>
            <Text style={styles.title}>LifeBuddy</Text>
            <Text style={styles.subtitle}>Your AI Health Companion</Text>
          </View>
          <TouchableOpacity
            style={styles.voiceBtn}
            onPress={() => router.push("/call")}
          >
            <LinearGradient
              colors={["#10B981", "#059669"]}
              start={{ x: 0, y: 0 }}
              end={{ x: 1, y: 1 }}
              style={styles.voiceBtnGradient}
            >
              <Ionicons name="mic" size={18} color="#fff" />
              <Text style={styles.voiceBtnText}>Voice</Text>
            </LinearGradient>
          </TouchableOpacity>
        </View>
      </LinearGradient>

      <FlatList
        ref={flatListRef}
        data={messages}
        renderItem={renderItem}
        keyExtractor={(item) => item.id}
        contentContainerStyle={styles.listContent}
        style={styles.list}
        showsVerticalScrollIndicator={false}
        keyboardShouldPersistTaps="handled"
      />

      <Animated.View style={[styles.footer, { marginBottom: keyboardHeight }]}>
        {selectedImages.length > 0 && (
          <ScrollView
            horizontal
            style={styles.previewContainer}
            showsHorizontalScrollIndicator={false}
          >
            {selectedImages.map((uri, idx) => (
              <View key={idx} style={styles.previewWrapper}>
                <Image source={{ uri }} style={styles.previewImage} />
                <TouchableOpacity
                  style={styles.removePreview}
                  onPress={() => removeImage(idx)}
                >
                  <View style={styles.removePreviewBg}>
                    <Ionicons name="close" size={14} color="#fff" />
                  </View>
                </TouchableOpacity>
              </View>
            ))}
          </ScrollView>
        )}

        <View style={styles.inputContainer}>
          <TouchableOpacity
            style={styles.attachBtn}
            onPress={pickImage}
            activeOpacity={0.7}
          >
            <Ionicons
              name="image-outline"
              size={24}
              color={Colors.light.tint}
            />
          </TouchableOpacity>

          <TextInput
            style={styles.input}
            value={input}
            onChangeText={setInput}
            placeholder="How can I help you today?"
            placeholderTextColor={Colors.light.textSecondary}
            onSubmitEditing={handleSend}
            multiline
          />

          <TouchableOpacity
            style={[
              styles.sendButton,
              ((!input && selectedImages.length === 0) || loading) &&
                styles.disabledBtn,
            ]}
            onPress={handleSend}
            disabled={loading || (!input && selectedImages.length === 0)}
            activeOpacity={0.8}
          >
            <LinearGradient
              colors={
                (!input && selectedImages.length === 0) || loading
                  ? ["#D1D5DB", "#9CA3AF"]
                  : ["#6366F1", "#8B5CF6"]
              }
              start={{ x: 0, y: 0 }}
              end={{ x: 1, y: 1 }}
              style={styles.sendButtonGradient}
            >
              {loading ? (
                <ActivityIndicator color="#fff" size="small" />
              ) : (
                <Ionicons name="arrow-up" size={20} color="#fff" />
              )}
            </LinearGradient>
          </TouchableOpacity>
        </View>
      </Animated.View>
    </SafeAreaView>
  );
}

const styles = StyleSheet.create({
  container: {
    flex: 1,
    backgroundColor: "#F8FAFC",
  },
  headerGradient: {
    paddingTop: Platform.OS === "android" ? 40 : 0,
  },
  header: {
    paddingHorizontal: 20,
    paddingVertical: 16,
    flexDirection: "row",
    justifyContent: "space-between",
    alignItems: "center",
  },
  title: {
    fontSize: 26,
    fontWeight: "800",
    color: "#fff",
    letterSpacing: -0.5,
  },
  subtitle: {
    fontSize: 13,
    color: "rgba(255,255,255,0.85)",
    fontWeight: "500",
    marginTop: 2,
  },
  voiceBtn: {
    borderRadius: 24,
    overflow: "hidden",
  },
  voiceBtnGradient: {
    flexDirection: "row",
    alignItems: "center",
    paddingVertical: 10,
    paddingHorizontal: 18,
    borderRadius: 24,
  },
  voiceBtnText: {
    color: "#fff",
    fontWeight: "700",
    marginLeft: 6,
    fontSize: 14,
  },
  list: { flex: 1 },
  listContent: {
    padding: 16,
    paddingBottom: 24,
  },
  msgContainer: {
    maxWidth: "82%",
    padding: 16,
    borderRadius: 20,
    marginBottom: 12,
  },
  userMsg: {
    alignSelf: "flex-end",
    backgroundColor: "#6366F1",
    borderBottomRightRadius: 6,
    marginLeft: 50,
    shadowColor: "#6366F1",
    shadowOffset: { width: 0, height: 4 },
    shadowOpacity: 0.2,
    shadowRadius: 8,
    elevation: 4,
  },
  botMsg: {
    alignSelf: "flex-start",
    backgroundColor: "#fff",
    borderBottomLeftRadius: 6,
    shadowColor: "#000",
    shadowOffset: { width: 0, height: 2 },
    shadowOpacity: 0.06,
    shadowRadius: 12,
    elevation: 3,
    marginRight: 50,
    borderWidth: 1,
    borderColor: "#F1F5F9",
  },
  userText: {
    color: "#fff",
    fontSize: 16,
    lineHeight: 24,
    fontWeight: "500",
  },
  footer: {
    backgroundColor: "#fff",
    borderTopWidth: 1,
    borderTopColor: "#F1F5F9",
    shadowColor: "#000",
    shadowOffset: { width: 0, height: -4 },
    shadowOpacity: 0.04,
    shadowRadius: 12,
    elevation: 8,
  },
  inputContainer: {
    flexDirection: "row",
    padding: 12,
    alignItems: "flex-end",
  },
  attachBtn: {
    padding: 10,
    marginRight: 4,
    borderRadius: 12,
  },
  input: {
    flex: 1,
    backgroundColor: "#F1F5F9",
    borderRadius: 24,
    paddingHorizontal: 18,
    paddingVertical: 12,
    marginRight: 10,
    fontSize: 16,
    maxHeight: 120,
    color: "#1F2937",
    borderWidth: 1,
    borderColor: "#E2E8F0",
  },
  sendButton: {
    borderRadius: 24,
    overflow: "hidden",
  },
  sendButtonGradient: {
    width: 46,
    height: 46,
    borderRadius: 23,
    justifyContent: "center",
    alignItems: "center",
  },
  disabledBtn: {},
  thinkingContainer: {
    flexDirection: "row",
    alignItems: "center",
    paddingVertical: 8,
    paddingHorizontal: 4,
  },
  thinkingDot: {
    width: 8,
    height: 8,
    borderRadius: 4,
    backgroundColor: "#A5B4FC",
    marginRight: 4,
    opacity: 0.6,
  },
  thinkingDotDelay1: {
    opacity: 0.8,
  },
  thinkingDotDelay2: {
    opacity: 1,
  },
  thinkingText: {
    fontSize: 13,
    color: "#6B7280",
    marginLeft: 8,
    fontStyle: "italic",
    fontWeight: "500",
  },
  previewContainer: {
    paddingHorizontal: 12,
    paddingTop: 12,
    flexDirection: "row",
  },
  previewWrapper: {
    marginRight: 10,
    position: "relative",
  },
  previewImage: {
    width: 72,
    height: 72,
    borderRadius: 12,
    borderWidth: 2,
    borderColor: "#E2E8F0",
  },
  removePreview: {
    position: "absolute",
    top: -6,
    right: -6,
  },
  removePreviewBg: {
    backgroundColor: "#EF4444",
    borderRadius: 12,
    width: 24,
    height: 24,
    justifyContent: "center",
    alignItems: "center",
    shadowColor: "#EF4444",
    shadowOffset: { width: 0, height: 2 },
    shadowOpacity: 0.3,
    shadowRadius: 4,
    elevation: 3,
  },
  imageContainer: {
    marginBottom: 10,
  },
  messageImage: {
    width: 220,
    height: 220,
    borderRadius: 16,
    marginBottom: 6,
  },
});

const markdownStyles = StyleSheet.create({
  body: {
    fontSize: 16,
    color: "#374151",
    lineHeight: 26,
  },
  heading1: {
    fontSize: 22,
    fontWeight: "700",
    marginVertical: 12,
    color: "#111827",
  },
  heading2: {
    fontSize: 18,
    fontWeight: "600",
    marginVertical: 10,
    color: "#1F2937",
  },
  heading3: {
    fontSize: 16,
    fontWeight: "600",
    marginVertical: 8,
    color: "#374151",
  },
  strong: {
    fontWeight: "700",
    color: "#111827",
  },
  em: {
    fontStyle: "italic",
    color: "#4B5563",
  },
  link: {
    color: "#6366F1",
    textDecorationLine: "underline",
  },
  list_item: {
    marginVertical: 4,
  },
  bullet_list: {
    marginVertical: 8,
  },
  ordered_list: {
    marginVertical: 8,
  },
  code_inline: {
    backgroundColor: "#F3F4F6",
    color: "#6366F1",
    paddingHorizontal: 6,
    paddingVertical: 2,
    borderRadius: 4,
    fontFamily: Platform.select({ ios: "Menlo", android: "monospace" }),
    fontSize: 14,
  },
  code_block: {
    backgroundColor: "#F3F4F6",
    padding: 12,
    borderRadius: 8,
    marginVertical: 8,
  },
  blockquote: {
    backgroundColor: "#F8FAFC",
    borderLeftWidth: 4,
    borderLeftColor: "#6366F1",
    paddingLeft: 12,
    paddingVertical: 8,
    marginVertical: 8,
  },
});
