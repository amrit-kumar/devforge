/*
 * DevForge's scaffolder actions (DF-20), so that a service created from a golden path inside Backstage comes out the way
 * DevForge's own scaffolder makes it:
 *
 * - devforge:fetch:policies copies the platform's policies into the service, whose CI checks its chart against them
 *   (DF-15). Backstage's fetch:plain cannot: for a template read from a file it refuses any path outside the template's
 *   folder, and policies/ is not in it.
 * - devforge:publish:local writes the finished service to generated/<name>, next to the repository, where the catalog's
 *   generated/* location finds it. Creating a repository instead needs credentials and the authority to use them,
 *   which stays an operator's decision (templates/java-service/template.yaml).
 */
import { coreServices, createBackendModule } from '@backstage/backend-plugin-api';
import { createTemplateAction, scaffolderActionsExtensionPoint } from '@backstage/plugin-scaffolder-node';
import { copyFile, cp, mkdir, readdir } from 'node:fs/promises';
import { relative, resolve, sep } from 'node:path';

export function createFetchPoliciesAction(policiesDirectory: string) {
  return createTemplateAction({
    id: 'devforge:fetch:policies',
    description: "Copies the platform's policies, policies/*.rego, into the service's policy/ directory.",
    schema: {
      input: {},
      output: {
        policies: z => z.array(z.string()).describe('The policy files copied'),
      },
    },
    async handler(ctx) {
      // No policies directory fails the task: a service whose CI has no platform policy to check against is off the
      // golden path.
      const rules = (await readdir(policiesDirectory)).filter(name => name.endsWith('.rego')).sort();
      await mkdir(resolve(ctx.workspacePath, 'policy'), { recursive: true });
      for (const rule of rules) {
        await copyFile(resolve(policiesDirectory, rule), resolve(ctx.workspacePath, 'policy', rule));
      }
      ctx.logger.info(`Copied ${rules.join(', ')} into policy/`);
      ctx.output('policies', rules);
    },
  });
}

export function createPublishLocalAction(generatedDirectory: string) {
  return createTemplateAction({
    id: 'devforge:publish:local',
    description: 'Writes the rendered service to generated/<name>, refusing a name that is already taken.',
    schema: {
      input: {
        name: z =>
          z
            .string()
            .regex(/^[a-z][a-z0-9-]{2,39}$/)
            .describe('The service name, which becomes its directory name'),
      },
      output: {
        path: z => z.string().describe('Where the service was written'),
      },
    },
    async handler(ctx) {
      const target = resolve(generatedDirectory, ctx.input.name);
      await mkdir(generatedDirectory, { recursive: true });
      // Claiming the name is the non-recursive mkdir, which fails if the directory exists: an existing service is
      // someone's work, so it is refused rather than merged into, even by two requests racing for one name.
      try {
        await mkdir(target);
      } catch (error) {
        if ((error as NodeJS.ErrnoException).code === 'EEXIST') {
          throw new Error(`${target} already exists; a generated service is never written over`);
        }
        throw error;
      }
      // Build output is not template. An IDE building the skeleton leaves target/ behind - gitignored, so nobody sees
      // it - and fetch:template copies whatever is there. DevForge's own scaffolder skips it the same way.
      await cp(ctx.workspacePath, target, {
        recursive: true,
        filter: source => !relative(ctx.workspacePath, source).split(sep).includes('target'),
      });
      ctx.logger.info(`Wrote ${target}`);
      ctx.output('path', target);
    },
  });
}

export default createBackendModule({
  pluginId: 'scaffolder',
  moduleId: 'devforge-actions',
  register({ registerInit }) {
    registerInit({
      deps: { config: coreServices.rootConfig, scaffolder: scaffolderActionsExtensionPoint },
      async init({ config, scaffolder }) {
        // Both resolved from the backend's working directory, like the catalog's file locations in app-config.yaml.
        scaffolder.addActions(
          createFetchPoliciesAction(resolve(config.getString('devforge.policiesDirectory'))),
          createPublishLocalAction(resolve(config.getString('devforge.generatedDirectory'))),
        );
      },
    });
  },
});
