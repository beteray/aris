# A.R.I.S. Plugins

Plugins are manifest-driven in the current build. A loaded manifest whose declared tools exist is `PARTIAL`, not fully `WORKING`, because arbitrary executable plugin code is not loaded. Later executable plugins require an explicit safe plugin API and capability-specific health checks.
