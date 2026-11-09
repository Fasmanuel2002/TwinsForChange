import { RenderMode, ServerRoute } from '@angular/ssr';

// Static output only (angular.json "outputMode": "static"):
// /chat (it reads localStorage) and /practice render in the browser from the app shell (index.csr.html).
// /architecture is hidden on purpose. To re-enable, add back:
//   { path: 'architecture', renderMode: RenderMode.Prerender },
export const serverRoutes: ServerRoute[] = [
  { path: 'practice', renderMode: RenderMode.Client },
  { path: '**', renderMode: RenderMode.Client },
];
