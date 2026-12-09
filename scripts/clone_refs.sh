#!/usr/bin/env bash
set -u
mkdir -p _references
clone_ref() {
  local repo="$1"
  local name="${repo##*/}"
  if [ -d "_references/$name/.git" ]; then
    echo "Already present: $repo"
    return 0
  fi
  if git clone --depth 1 "https://github.com/$repo.git" "_references/$name"; then
    echo "Cloned: $repo"
  else
    echo "Clone failed: $repo" >&2
  fi
}
clone_ref anniedoris/design_qa
clone_ref hltcoe/conformal-context-engineering
clone_ref n4feng/ResponseQualityAssessment
clone_ref aimalrehman92/conformal-rag
clone_ref debu-sinha/conformal-rag-guardrails
