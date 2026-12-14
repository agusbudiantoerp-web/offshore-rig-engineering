from deap import base
from deap import creator
from deap import tools

import random
import numpy

import matplotlib.pyplot as plt
import seaborn as sns

from engineering_validation.reviewed_solvers import elitism_reviewed as elitism
from engineering_validation import StaticPipelayInputs, ValidationError
from engineering_validation.static_pipelay_adapter import run_validated_static_pipelay

# thetaPT = 0...5  # Angle of inclination of firing line from horizontal, [deg]
# LFL = 80...150  # Length of pipe on inclined firing line, [m]
# RB = 100...250   # Radius of over-bend curve  between stinger and straight section of firing line, [m]
# ELPT = 5...15   # Height of Point of Tangent above  Reference Point (sternpost at keel level),[m]
# LPT = 5...20  # Horizontal distance between Point of Tangent and Reference Point, [m]
# ELWL = 3...20  # Elevation of Water Level above Reference Point, [m]
# LMP = 2...10   # Horizontal distance between Reference Point and Marriage Point, [m]
# RS = 100...250  # Stinger radius, [m]
# CL = 40...80  # Chord length of the stinger between the Marriage Point and the
#               # Lift-Off Point at the second from last roller , [m]

BOUNDS_LOW = [0, 80, 100, 5, 5, 3, 2, 100, 40]
BOUNDS_HIGH = [5, 150, 250, 15, 20, 20, 10, 250, 80]

NUM_OF_PARAMS = len(BOUNDS_HIGH)

# Genetic Algorithm constants:
POPULATION_SIZE = 250
P_CROSSOVER = 0.9  # probability for crossover
P_MUTATION = 0.5   # probability for mutating an individual
MAX_GENERATIONS = 50
HALL_OF_FAME_SIZE = 5
CROWDING_FACTOR = 20.0  # crowding factor for crossover and mutation

PENALTY_VALUE = 10.0    # inherited legacy constant; reviewed infeasibility penalty is defined below

# These are inherited GA search filters, not a verified design-code acceptance envelope.
MIN_TOUCHDOWN_STRESS_RATIO = 0.3
MAX_TOUCHDOWN_STRESS_RATIO = 0.6
MAX_BARGE_STRESS_RATIO = 0.9
INFEASIBLE_FITNESS = 1.0e12

# set the random seed:
RANDOM_SEED = 42
random.seed(RANDOM_SEED)

toolbox = base.Toolbox()

# Register DEAP classes idempotently so reruns/reloads do not silently
# replace classes already referenced by existing populations/toolboxes.
if not hasattr(creator, "FitnessMin"):
    creator.create("FitnessMin", base.Fitness, weights=(-1.0,))
elif tuple(creator.FitnessMin.weights) != (-1.0,):
    raise RuntimeError("Existing DEAP FitnessMin has incompatible objective weights")

if not hasattr(creator, "Individual"):
    creator.create("Individual", list, fitness=creator.FitnessMin)
elif not issubclass(creator.Individual, list) or not hasattr(creator.Individual, "fitness"):
    raise RuntimeError("Existing DEAP Individual class is incompatible")


# define the hyperparameter attributes individually:
for i in range(NUM_OF_PARAMS):
    # "hyperparameter_0", "hyperparameter_1", ...
    toolbox.register("hyperparameter_" + str(i),
                     random.uniform,
                     BOUNDS_LOW[i],
                     BOUNDS_HIGH[i])


# create a tuple containing an attribute generator for each param searched:
hyperparameters = ()

for i in range(NUM_OF_PARAMS):
    hyperparameters = hyperparameters + (toolbox.__getattribute__("hyperparameter_" + str(i)),)

# create the individual operator to fill up an Individual instance:
toolbox.register("individualCreator",
                 tools.initCycle,
                 creator.Individual,
                 hyperparameters,
                 n=1)


# create the population operator to generate a list of individuals:
toolbox.register("populationCreator", tools.initRepeat, list, toolbox.individualCreator)


# fitness calculation
def piplayStatic(individual):
    """Reviewed fitness adapter; valid force is explicitly evaluated in tonne-force."""
    data = StaticPipelayInputs(
        ODs=323.9, ts=14.2, Es=207, SMYS=358, rho_s=7850,
        tFBE=0.5, rhoFBE=1300, tconc=50, rho_conc=2250,
        d=50, rho_sea=1025, mu_roller=0.1,
        thetaPT=individual[0], LFL=individual[1], RB=individual[2],
        ELPT=individual[3], LPT=individual[4], ELWL=individual[5],
        LMP=individual[6], RS=individual[7], CL=individual[8],
    )
    try:
        result = run_validated_static_pipelay(data)
    except (ValidationError, ValueError, FloatingPointError, ArithmeticError):
        return INFEASIBLE_FITNESS,
    tension_tonnef = result["top_tension_tonnef"]
    tts_ratio = result["touchdown_stress_ratio"]
    barge_ratio = result["barge_steel_stress_ratio"]
    if not all(numpy.isfinite(x) for x in (tension_tonnef, tts_ratio, barge_ratio)):
        return 1.0e12,
    if (tts_ratio > MAX_TOUCHDOWN_STRESS_RATIO
            or tts_ratio < MIN_TOUCHDOWN_STRESS_RATIO
            or barge_ratio > MAX_BARGE_STRESS_RATIO):
        return 1.0e12,
    return tension_tonnef,


toolbox.register("evaluate", piplayStatic)

# genetic operators:
toolbox.register("select", tools.selTournament, tournsize=2)
toolbox.register("mate",
                 tools.cxSimulatedBinaryBounded,
                 low=BOUNDS_LOW,
                 up=BOUNDS_HIGH,
                 eta=CROWDING_FACTOR)

toolbox.register("mutate",
                 tools.mutPolynomialBounded,
                 low=BOUNDS_LOW,
                 up=BOUNDS_HIGH,
                 eta=CROWDING_FACTOR,
                 indpb=1.0 / NUM_OF_PARAMS)


# Genetic Algorithm flow:
def main():

    # create initial population (generation 0):
    population = toolbox.populationCreator(n=POPULATION_SIZE)

    # prepare the statistics object:
    stats = tools.Statistics(lambda ind: ind.fitness.values)
    stats.register("min", numpy.min)
    stats.register("avg", numpy.mean)

    # define the hall-of-fame object:
    hof = tools.HallOfFame(HALL_OF_FAME_SIZE)

    # perform the Genetic Algorithm flow with hof feature added:
    population, logbook = elitism.eaSimpleWithElitism(population,
                                                      toolbox,
                                                      cxpb=P_CROSSOVER,
                                                      mutpb=P_MUTATION,
                                                      ngen=MAX_GENERATIONS,
                                                      stats=stats,
                                                      halloffame=hof,
                                                      verbose=True)


    # print info for best solution found:
    best = hof.items[0]
    print("-- Best Individual = ", best)
    print("-- Best Fitness = ", best.fitness.values[0])

    print()
    print("Double check: ")
    # Pipe data
    ODs = 323.9  # Outer diameter of steel pipe, [mm]
    ts = 14.2  # Wall thickness of steel pipe, [mm]
    Es = 207  # Young's modulus of steel, [GPa]
    SMYS = 358  # SMYS for X52 steel, [MPa]
    rho_s = 7850  # Density of steel,[kg⋅m^−3]
    tFBE = 0.5  # Thickness of FBE insulation layer, [mm]
    rhoFBE = 1300  # Density of FBE, [kg⋅m^−3]
    tconc = 50  # Thickness of concrete coating,[mm]
    rho_conc = 2250  # Density of concrete,[kg⋅m^−3]

    # Environmental data
    d = 50  # Water depth, [m]
    rho_sea = 1025  # Density of seawater,[kg⋅m^−3]

    # Pipe Launch Rollers
    mu_roller = 0.1  # Roller friction for pipe on stinger.

    # Lay-Barge Input Data
    thetaPT = best[0]  # Angle of inclination of firing line from horizontal, [deg]
    LFL = best[1]  # Length of pipe on inclined firing line, [m]
    RB = best[2]  # Radius of over-bend curve  between stinger and straight section of firing line, [m]
    ELPT = best[3]  # Height of Point of Tangent above  Reference Point (sternpost at keel level),[m]
    LPT = best[4]  # Horizontal distance between Point of Tangent and Reference Point, [m]
    ELWL = best[5]  # Elevation of Water Level above Reference Point, [m]
    LMP = best[6]  # Horizontal distance between Reference Point and Marriage Point, [m]
    RS = best[7]  # Stinger radius, [m]
    CL = best[8]  # Chord length of the stinger between the Marriage Point and the
    # Lift-Off Point at the second from last roller , [m]

    if best.fitness.values[0] >= INFEASIBLE_FITNESS:
        raise RuntimeError("Genetic Algorithm found no feasible candidate; do not report a best engineering configuration.")
    checked = run_validated_static_pipelay(StaticPipelayInputs(
        ODs=ODs, ts=ts, Es=Es, SMYS=SMYS, rho_s=rho_s, tFBE=tFBE,
        rhoFBE=rhoFBE, tconc=tconc, rho_conc=rho_conc, d=d, rho_sea=rho_sea,
        mu_roller=mu_roller, thetaPT=thetaPT, LFL=LFL, RB=RB, ELPT=ELPT,
        LPT=LPT, ELWL=ELWL, LMP=LMP, RS=RS, CL=CL,
    ))
    Ttens_tonnef = checked["top_tension_tonnef"]
    TTS_ratio = checked["touchdown_stress_ratio"]
    TopS_ratio = checked["barge_steel_stress_ratio"]

    print("Ttens_tonnef: ", Ttens_tonnef, )
    print("TTS_ratio: ", TTS_ratio, " < 0.6")
    print("TopS_ratio: ", TopS_ratio, " < 0.9")

    # extract statistics:
    minFitnessValues, meanFitnessValues = logbook.select("min", "avg")

    # plot statistics:
    sns.set_style("whitegrid")
    plt.plot(minFitnessValues, color='red')
    plt.plot(meanFitnessValues, color='green')
    plt.xlabel('Generation')
    plt.ylabel('Min / Average Fitness')
    plt.title('Min and Average fitness over Generations')
    plt.savefig("gen.png")
    plt.show()


if __name__ == "__main__":
    main()
