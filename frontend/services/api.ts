import { API_URL } from "../constants/config";

export interface StreamCallbacks {
  onNodeStart?: (node: string) => void;
  onNodeComplete?: (node: string) => void;
  onToken?: (token: string) => void;
  onSuccess?: (response: any) => void;
  onError?: (error: any) => void;
}

export const sendMessage = async (
  options: {
    query?: string;
    audioUri?: string;
    imageUris?: string[];
    sessionId?: string;
  },
  callbacks: StreamCallbacks,
) => {
  const { query, audioUri, imageUris, sessionId } = options;
  const formData = new FormData();

  if (query) formData.append("query", query);
  if (sessionId) formData.append("session_id", sessionId);

  if (audioUri) {
    const filename = audioUri.split("/").pop() || "recording.m4a";
    formData.append("audio", {
      uri: audioUri,
      type: "audio/m4a", // Adjust if needed
      name: filename,
    } as any);
  }

  if (imageUris && imageUris.length > 0) {
    imageUris.forEach((uri, index) => {
      const filename = uri.split("/").pop() || `image_${index}.jpg`;
      const match = /\.(\w+)$/.exec(filename);
      const type = match ? `image/${match[1]}` : `image/jpeg`;
      formData.append("images", {
        uri,
        type,
        name: filename,
      } as any);
    });
  }

  console.log("\n==================================================");
  console.log(`📤 [API REQUEST] POST ${API_URL}/agent/query`);
  console.log("--------------------------------------------------");
  if (query) console.log("   📝 Query:", query);
  if (sessionId) console.log("   🆔 Session:", sessionId);
  if (audioUri) console.log("   🎤 Audio:", audioUri);
  if (imageUris?.length)
    console.log("   📸 Images:", imageUris.length, "files");

  if ((formData as any)._parts) {
    console.log(
      "   📦 FormData Parts:",
      (formData as any)._parts.map((p: any) => p[0]).join(", "),
    );
  }
  console.log("==================================================\n");

  // Use XMLHttpRequest for streaming in React Native
  const xhr = new XMLHttpRequest();
  xhr.open("POST", `${API_URL}/agent/query`);
  xhr.setRequestHeader("Accept", "text/event-stream");
  // Do NOT set Content-Type for FormData, browser/RN sets it with boundary

  let seenBytes = 0;
  let buffer = "";
  let successCalled = false;

  xhr.onreadystatechange = () => {
    if (xhr.readyState === 3 || xhr.readyState === 4) {
      const chunk = xhr.responseText.substring(seenBytes);
      if (chunk.length > 0) {
        seenBytes = xhr.responseText.length;
        const result = processChunk(buffer + chunk, callbacks);
        buffer = result.remaining;
        if (result.completed) successCalled = true;
      }
    }
  };

  xhr.onload = () => {
    // Process any remaining buffered data
    if (buffer.length > 0) {
      const result = processChunk(buffer, callbacks);
      if (result.completed) successCalled = true;
      buffer = "";
    }
    console.log("   [API] Completed with status:", xhr.status);
    if (xhr.status >= 400) {
      if (callbacks.onError)
        callbacks.onError(new Error(`API Error: ${xhr.status}`));
    } else if (!successCalled) {
      // Fallback: ensure onSuccess is called even if the "complete" SSE event was missed
      callbacks.onSuccess?.({});
    }
  };

  xhr.onerror = (e) => {
    console.error("   [API] Network Error:", e);
    if (callbacks.onError) callbacks.onError(e);
  };

  xhr.send(formData);
};

const processChunk = (
  chunk: string,
  callbacks: StreamCallbacks,
): { remaining: string; completed: boolean } => {
  const lines = chunk.split("\n");
  // Keep the last element as remaining buffer if the chunk doesn't end with a newline
  // (it could be an incomplete SSE line that will be continued in the next chunk)
  const remaining = chunk.endsWith("\n") ? "" : lines.pop() || "";
  let completed = false;

  for (const line of lines) {
    const trimmed = line.trim();
    if (trimmed.startsWith("data: ")) {
      try {
        const jsonStr = trimmed.substring(6);
        const data = JSON.parse(jsonStr);

        if (data.type === "node_start" && data.node) {
          callbacks.onNodeStart?.(data.node);
        } else if (data.type === "node_complete" && data.node) {
          callbacks.onNodeComplete?.(data.node);
        } else if (data.type === "token" && data.token) {
          callbacks.onToken?.(data.token);
        } else if (data.type === "complete") {
          callbacks.onSuccess?.(data);
          completed = true;
        }
      } catch (e) {
        // Partial JSON or parse error, ignore
      }
    }
  }

  return { remaining, completed };
};
