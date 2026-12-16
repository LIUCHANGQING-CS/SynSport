<script setup lang="ts">
defineProps<{ question: { title: string; options: string[] }; counts: number[]; percentages: (number | null)[]; intervals?: ([number, number] | null)[] }>()
</script>

<template>
  <table class="data-table mt-2">
    <caption class="sr-only">{{ question.title }}</caption>
    <thead><tr><th scope="col">Option</th><th scope="col">Responses</th><th scope="col">Share</th><th v-if="intervals" scope="col">95% interval</th></tr></thead>
    <tbody>
      <tr v-for="(option, index) in question.options" :key="index">
        <th scope="row" class="font-normal">{{ option }}</th>
        <td class="tabular-nums">{{ counts[index] }}</td>
        <td class="tabular-nums">{{ percentages[index] === null ? '—' : percentages[index] + '%' }}</td>
        <td v-if="intervals" class="tabular-nums">{{ intervals[index] ? intervals[index]?.join('–') + '%' : '—' }}</td>
      </tr>
    </tbody>
  </table>
</template>
