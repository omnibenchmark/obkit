#!/usr/bin/env bash

export OBKIT_VERSION=$(grep '^Version:' ../../r/obkit/DESCRIPTION | cut -d' ' -f2)
rattler-build build --recipe recipe.yaml -c conda-forge

# upload
export PREFIX_API_KEY=$(grep '^PREFIX_DEV_TOKEN=' ~/.credentials | cut -d= -f2-)
rattler-build upload prefix -c almost-conductor output/noarch/r-obkit-*.conda
