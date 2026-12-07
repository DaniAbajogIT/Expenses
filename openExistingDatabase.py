from openDatabase import openDatabase


def openExistingDatabase(path):
    return openDatabase(path, requireExistingFormat=True)
