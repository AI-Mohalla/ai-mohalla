import { defineConfig } from 'astro/config';
import starlight from '@astrojs/starlight';

export default defineConfig({
  site: process.env.PUBLIC_DOCS_URL || 'http://localhost:4321',
  integrations: [
    starlight({
      title: 'AI Mohalla Docs',
      description: 'A thoughtful starting point for using AI Mohalla and building with its API.',
      logo: {
        light: './src/assets/logo-primary.svg',
        dark: './src/assets/logo-white.svg',
        alt: 'AI Mohalla documentation',
        replacesTitle: true,
      },
      favicon: '/brand/favicon.ico',
      customCss: ['./src/styles/custom.css'],
      credits: false,
      components: {
        ThemeSelect: './src/components/ThemeSelect.astro',
        SiteTitle: './src/components/SiteTitle.astro',
      },
      sidebar: [
        { label: 'Welcome', link: '/' },
        { label: 'Start here', items: ['start/introduction', 'start/quickstart'] },
        { label: 'Using Mohalla', items: ['using/your-first-goal', 'using/preferences', 'using/results-and-traces', 'using/workflows', 'using/providers-and-billing', 'using/experiment-labs', 'using/examples'] },
        { label: 'API developers', items: ['developers/quickstart', 'developers/capabilities', 'developers/chat-and-workflows', 'developers/providers-and-billing', 'developers/errors', 'developers/workspace-and-labs', 'developers/reference'] },
        { label: 'Help & expectations', items: ['help/troubleshooting', 'help/current-limitations'] },
      ],
      head: [{ tag: 'link', attrs: { rel: 'apple-touch-icon', href: '/brand/icon-180.png' } }],
    }),
  ],
});
