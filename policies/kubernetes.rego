# Organisational rules for what a service may run in the cluster (DF-15). conftest evaluates them against the rendered
# chart - locally, and in every generated service's CI - so a manifest that breaks one fails before anything is applied.
# Each message says what is wrong and why the rule exists; a bare "denied" teaches nobody anything.
package main

import rego.v1

deployment if input.kind == "Deployment"

containers contains container if {
	deployment
	some container in input.spec.template.spec.containers
}

deny contains msg if {
	some container in containers
	not container.readinessProbe
	msg := sprintf("%s/%s: no readinessProbe - a pod that cannot report ready still receives traffic", [input.metadata.name, container.name])
}

deny contains msg if {
	some container in containers
	not container.livenessProbe
	msg := sprintf("%s/%s: no livenessProbe - a wedged process is never restarted", [input.metadata.name, container.name])
}

deny contains msg if {
	some container in containers
	not container.resources.requests.memory
	msg := sprintf("%s/%s: no memory request - the scheduler places the pod blind", [input.metadata.name, container.name])
}

deny contains msg if {
	some container in containers
	not container.resources.limits.memory
	msg := sprintf("%s/%s: no memory limit - one leak can starve everything else on the node", [input.metadata.name, container.name])
}

deny contains msg if {
	some container in containers
	not pinned(container.image)
	msg := sprintf("%s/%s: image %s is not pinned to a version - latest means whatever was pushed last", [input.metadata.name, container.name, container.image])
}

deny contains msg if {
	deployment
	not input.spec.template.spec.securityContext.runAsNonRoot
	msg := sprintf("%s: pod does not set securityContext.runAsNonRoot - a container running as root is a decision nobody made", [input.metadata.name])
}

deny contains msg if {
	input.kind == "Service"
	input.spec.type in {"LoadBalancer", "NodePort"}
	msg := sprintf("%s: Service type %s exposes the service outside the cluster - that is the platform ingress's job", [input.metadata.name, input.spec.type])
}

# A tag that is not "latest" (the last ':' segment, so a registry port is not mistaken for a tag), or a digest.
pinned(image) if {
	tag := regex.find_n(`:[^:/]+$`, image, 1)[0]
	tag != ":latest"
}

pinned(image) if contains(image, "@sha256:")
