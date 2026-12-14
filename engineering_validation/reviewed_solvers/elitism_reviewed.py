"""Reviewed DEAP elitism loop with explicit preconditions and evaluation checks.

This is an isolated review copy. The inherited optimizer helper remains unchanged.
"""
from __future__ import annotations

import math
from deap import algorithms, tools


def _evaluate_invalid(individuals, toolbox):
    invalid = [ind for ind in individuals if not ind.fitness.valid]
    fitnesses = list(toolbox.map(toolbox.evaluate, invalid))
    if len(fitnesses) != len(invalid):
        raise RuntimeError(
            "toolbox.map returned a different number of fitness results than invalid individuals"
        )
    for individual, fitness in zip(invalid, fitnesses):
        individual.fitness.values = fitness
    return invalid


def eaSimpleWithElitism(
    population, toolbox, cxpb, mutpb, ngen, stats=None,
    halloffame=None, verbose=__debug__,
):
    """DEAP eaSimple variant; validates the hall-of-fame contract before evaluation."""
    if halloffame is None:
        raise ValueError("halloffame parameter must not be empty!")
    if population is None or len(population) == 0:
        raise ValueError("population must contain at least one individual")
    if not isinstance(ngen, int) or isinstance(ngen, bool) or ngen < 0:
        raise ValueError("ngen must be a non-negative integer")
    if not all(math.isfinite(float(p)) and 0.0 <= float(p) <= 1.0 for p in (cxpb, mutpb)):
        raise ValueError("cxpb and mutpb must be finite probabilities in [0, 1]")
    if not hasattr(halloffame, "items") or not hasattr(halloffame, "maxsize"):
        raise TypeError("halloffame must provide DEAP HallOfFame items and maxsize")
    if halloffame.maxsize <= 0 or halloffame.maxsize >= len(population):
        raise ValueError("halloffame maxsize must be positive and smaller than population size")

    logbook = tools.Logbook()
    logbook.header = ["gen", "nevals"] + (stats.fields if stats else [])

    invalid_ind = _evaluate_invalid(population, toolbox)
    halloffame.update(population)
    hof_size = len(halloffame.items)
    if hof_size >= len(population):
        raise ValueError("hall-of-fame currently occupies the entire population")

    record = stats.compile(population) if stats else {}
    logbook.record(gen=0, nevals=len(invalid_ind), **record)
    if verbose:
        print(logbook.stream)

    for gen in range(1, ngen + 1):
        offspring = toolbox.select(population, len(population) - hof_size)
        offspring = algorithms.varAnd(offspring, toolbox, cxpb, mutpb)
        invalid_ind = _evaluate_invalid(offspring, toolbox)
        offspring.extend(halloffame.items)
        halloffame.update(offspring)
        population[:] = offspring
        record = stats.compile(population) if stats else {}
        logbook.record(gen=gen, nevals=len(invalid_ind), **record)
        if verbose:
            print(logbook.stream)

    return population, logbook
