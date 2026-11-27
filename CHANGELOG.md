# Changelog

All notable changes to this project are documented here. The format follows
[Keep a Changelog](https://keepachangelog.com/en/1.1.0/) and the project uses
[Semantic Versioning](https://semver.org/).

## [Unreleased]

### Changed

- README: an intro to SendURL, how to get an API key, links to the feature pages, pricing and docs,
  and a Links section. Package metadata lists the API, pricing, repository, issues and changelog URLs.

## [0.1.0] - unreleased

### Added

- First release: `SendURL` (sync) and `AsyncSendURL` (async) clients for the SendURL REST API
  (API-key auth): account, links (create, list, get, update, delete, A/B test winner, stats,
  clicks, CSV export), analytics (overview, breakdown, clicks), folders, tags and domains.
- Auto-pagination iterators and single-page methods, typed responses (`TypedDict`), one
  exception per error kind, and retries with backoff for GET requests only.
