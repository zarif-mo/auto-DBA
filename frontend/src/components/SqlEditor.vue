<template>
  <div ref="container" class="sql-editor" aria-label="SQL editor" />
</template>

<script setup lang="ts">
import { onBeforeUnmount, onMounted, ref, watch } from "vue";

const props = defineProps<{ modelValue: string }>();
const emit = defineEmits<{ "update:modelValue": [value: string] }>();
const container = ref<HTMLElement | null>(null);
let editor: import("monaco-editor").editor.IStandaloneCodeEditor | null = null;

onMounted(async () => {
  const monaco = await import("monaco-editor");
  if (!container.value) return;
  editor = monaco.editor.create(container.value, {
    value: props.modelValue,
    language: "sql",
    theme: "vs-dark",
    automaticLayout: true,
    minimap: { enabled: false },
    fontSize: 14,
    lineNumbers: "on",
    tabSize: 2,
  });
  editor.onDidChangeModelContent(() =>
    emit("update:modelValue", editor?.getValue() ?? ""),
  );
});

watch(
  () => props.modelValue,
  (value) => {
    if (editor && editor.getValue() !== value) editor.setValue(value);
  },
);
onBeforeUnmount(() => editor?.dispose());
</script>
