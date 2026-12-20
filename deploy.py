from prefect.client.orchestration import get_client
from prefect.client.schemas.actions import WorkPoolCreate
from prefect.exceptions import ObjectNotFound
from prefect.schedules import Cron

from sismodata.flow import pipeline


def main():
    with get_client(sync_client=True) as client:
        try:
            pool = client.read_work_pool("sismodata")
        except ObjectNotFound:
            pool = client.create_work_pool(WorkPoolCreate(name="sismodata", type="process"))
        if pool.type != "process":
            raise RuntimeError("O pool sismodata precisa ser do tipo process.")

    deployment = pipeline.to_deployment(
        name="periodico",
        work_pool_name="sismodata",
        schedule=Cron("0 */6 * * *", timezone="UTC"),
        job_variables={"working_dir": "/app"},
    )
    print(f"Deployment cadastrado: {deployment.apply()}")


if __name__ == "__main__":
    main()

