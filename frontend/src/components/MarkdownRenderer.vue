<template>
  <div class="am-markdown" v-html="renderedHtml"></div>
</template>

<script setup lang="ts">
import { computed } from "vue";
import MarkdownIt from "markdown-it";

const props = defineProps<{ content: string }>();

const md = new MarkdownIt({
  html: false,
  linkify: true,
  breaks: true,
  typographer: false,
});

const renderedHtml = computed(() => md.render(props.content || ""));
</script>
