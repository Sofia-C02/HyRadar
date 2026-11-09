# ECE/CS528: RadarMOTR Research Project

This project extends RadarMOTR, a transformer neural network based on MOTRv2 that is able to track multiple objects in Range-Doppler maps. The objective of this project is to improve the performance of RadarMOTR through the implementation of a hybrid adaptive tracking approach along with model optimization.

## Repository Structure

This project uses RadarMOTR as a Git submodule.

- **Original repository:** [madeit07/RadarMOTR](https://github.com/madeit07/RadarMOTR)
- **Main repository:** [RadarMOTR-Research](https://github.com/Sofia-C02/RadarMOTR-Research)
- **RadarMOTR fork:** [Sofia-C02/RadarMOTR](https://github.com/Sofia-C02/RadarMOTR)

## Setup and Installation Steps

### 1. Clone the Repository

To clone the repository and initialize its submodules, run:

```bash
git clone --recurse-submodules https://github.com/Sofia-C02/RadarMOTR-Research.git
cd RadarMOTR-Research
```

If you already cloned the repository without initializing the submodules, run the following:

```bash
git submodule update --init --recursive
```

### 2. Select the Appropriate RadarMOTR Branch

The RadarMOTR submodule has separate branches for different hardware environments:

| Branch | Environment | Description |
|---|---|---|
| `master` | MSI Laptop | Standard RadarMOTR implementation |
| `jetson` | NVIDIA Jetson Orin Nano | Includes Jetson-specific modifications |

**MSI Laptop**

Use the standard RadarMOTR implementation:

```bash
cd RadarMOTR
git switch master
cd ..
```

**NVIDIA Jetson Orin Nano**

Switch the RadarMOTR submodule to the Jetson-specific branch:

```bash
cd RadarMOTR
git fetch origin
git switch jetson
git pull origin jetson
cd ..
```

### 3. Update the main repository

To retrieve the latest changes to the main research repository, run:

```bash
git pull
```

To restore the RadarMOTR submodule to the exact commit recorded by the main repository, run:

```bash
git submodule update --init --recursive
```

To retrieve the latest RadarMOTR changes for your current hardware branch, run:

```bash
cd RadarMOTR
git pull
cd ..
```

## Development and Git Workflow

The main repository and RadarMOTR submodule are independent Git repositories.

- Changes to research code should be committed in the main repository.
- Changes to RadarMOTR should be committed inside the submodule.
- Hardware-specific modifications should be committed to the corresponding RadarMOTR branch.

When committing changes to the main repository:

```bash
git add .
git commit -m "Describe your changes"
git push origin master
```

When committing changes to RadarMOTR:

```bash
cd RadarMOTR
git add .
git commit -m "Describe your changes"
git push origin <branch>
```

Replace `<branch>` with the appropriate branch name (`master` or `jetson`).