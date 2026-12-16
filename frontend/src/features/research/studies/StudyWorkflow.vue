<script setup lang="ts">
const stages = [
  {
    id: 'study-design',
    title: 'Design the study',
    detail: 'Define the research question, who can take part, how they will be recruited and what evidence you need. Write your analysis plan before collecting responses.',
    record: 'Keep the study protocol, eligibility criteria, sampling plan and planned analyses.',
  },
  {
    id: 'pilot-testing',
    title: 'Build and pilot the questionnaire',
    detail: 'Give each item a clear purpose and document its source and coding. Preview the instrument and pilot it with people similar to the intended participants. Use their feedback to identify confusing wording or answer options.',
    record: 'Record item sources, adaptations, pilot feedback and revisions. Keep pilot responses separate from formal study responses.',
  },
  {
    id: 'ethics-and-consent',
    title: 'Prepare consent and publish',
    detail: 'Document the ethics decision before recruitment. Tell participants what they will do, which data you collect, how long you retain it and whom they can contact. Explain how withdrawal works and any limits after submission.',
    record: 'Keep the ethics decision, participant information sheet, consent text and published instrument version.',
  },
  {
    id: 'data-collection',
    title: 'Collect responses',
    detail: 'Share the published study link with eligible participants. Let each participant decide whether to consent. If the instrument changes, create a new version and document when it was introduced.',
    record: 'Keep recruitment dates, the instrument version used and any deviations from the protocol.',
  },
  {
    id: 'analysis-and-export',
    title: 'Analyse and export',
    detail: 'Review response counts and item distributions. Document how you handle missing values and exclusions. Keep the original responses with the questionnaire, coding and processing records needed to interpret the results.',
    record: 'Keep the raw dataset, analysis decisions, export checksum and any scripts used to produce reported results.',
  },
]
</script>

<template>
  <section class="site-container py-10">
    <h1 class="text-4xl font-medium tracking-tight sm:text-5xl"> Study workflow </h1>
    <p lang="en" class="mt-4 max-w-2xl text-lg text-stone-600">Plan an academic study, collect responses with informed consent and document how the findings were produced.</p>
    <ol class="mt-8 max-w-4xl divide-y divide-stone-200 border-y border-stone-200">
      <li v-for="(stage, index) in stages" :id="stage.id" :key="stage.id" class="grid gap-4 py-6 sm:grid-cols-[3rem_1fr]">
        <span class="step-number">{{ index + 1 }}</span>
        <div lang="en" dir="ltr">
          <h2 class="text-xl font-semibold">{{ stage.title }}</h2>
          <p class="mt-2 leading-relaxed text-stone-700">{{ stage.detail }}</p>
          <p class="mt-3 border-s-2 border-blue-300 ps-4 text-sm leading-relaxed text-stone-600"><strong>Research record.</strong> {{ stage.record }}</p>
        </div>
      </li>
    </ol>
    <details lang="en" dir="ltr" class="faq-entry mt-6 max-w-4xl">
      <summary>Research terminology</summary>
      <dl class="definition-list mt-2">
        <div><dt>Research instrument</dt><dd>A questionnaire, scale or other tool used to collect research data.</dd></div>
        <div><dt>Pilot testing</dt><dd>A small trial used to check whether questions are clear and procedures are practical.</dd></div>
        <div><dt>Response</dt><dd>A participant’s submitted questionnaire. An item response is the answer to an individual question.</dd></div>
        <div><dt>Research workspace</dt><dd>The area where researchers manage projects, questionnaires and data.</dd></div>
      </dl>
    </details>
    <a href="/workspace" class="primary mt-8 inline-block"> Open researcher workspace </a>
  </section>
</template>
